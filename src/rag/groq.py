"""Bounded Groq requests and account-specific model discovery."""
import json
import math
import os
from http.client import HTTPException
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

BASE_URL = "https://api.groq.com/openai/v1"
MAX_REPLY_BYTES = 1024 * 1024
QUOTA_HEADERS = ("x-ratelimit-limit-requests", "x-ratelimit-remaining-requests",
                 "x-ratelimit-limit-tokens", "x-ratelimit-remaining-tokens")


class NoRedirect(HTTPRedirectHandler):
    """The key must never follow a redirection to another host."""
    def redirect_request(self, request, fp, code, msg, headers, new_url):
        return None


class GroqError(RuntimeError):
    def __init__(self, message, status=503):
        super().__init__(message)
        self.status = status


class GroqClient:
    def __init__(self, key, timeout=20):
        if not key or any(char.isspace() for char in key):
            raise ValueError("Set GROQ_API_KEY in the server environment.")
        if not math.isfinite(timeout) or not 1 <= timeout <= 90:
            raise ValueError("GROQ_TIMEOUT_SECONDS must be between 1 and 90.")
        self._key = key
        self.timeout = timeout
        self._opener = build_opener(NoRedirect())
        self.observed_limits = {}
        self._blocked_until, self._blocked_status = 0.0, 503

    def cooling_down(self):
        return monotonic() < self._blocked_until

    def _cooldown(self, seconds, status):
        self._blocked_until, self._blocked_status = monotonic() + seconds, status

    def _limits(self, headers):
        if headers is not None:
            self.observed_limits = {key: int(value) for key in QUOTA_HEADERS
                          if (value := headers.get(key, "")).isascii() and value.isdigit() and len(value) <= 12}

    def request(self, path, payload=None):
        body = json.dumps(payload, allow_nan=False).encode() if payload is not None else None
        if body is not None and self.cooling_down():
            raise GroqError("Groq is temporarily paused after a provider error.", self._blocked_status)
        request = Request(BASE_URL + path, data=body, headers={
            "Authorization": "Bearer " + self._key, "Content-Type": "application/json", "User-Agent": "MaintenanceLab/1.0",
        })
        for attempt in range(3):
            try:
                with self._opener.open(request, timeout=self.timeout) as response:
                    self._limits(getattr(response, "headers", None))
                    data = response.read(MAX_REPLY_BYTES + 1)
                if len(data) > MAX_REPLY_BYTES:
                    raise GroqError("Groq returned an oversized response.", 502)
                return json.loads(data)
            except HTTPError as exc:
                status = exc.code
                self._limits(exc.headers)
                retry_after = exc.headers.get("Retry-After", "")
                exc.close()
                try:
                    delay_hint = float(retry_after)
                    if not math.isfinite(delay_hint) or delay_hint < 0:
                        delay_hint = None
                except ValueError:
                    delay_hint = None
                if status in (401, 403):
                    if body is not None:
                        self._cooldown(60, 503)
                    raise GroqError("Groq rejected the configured credentials or permissions.") from None
                if status in (429, 502, 503, 504):
                    if body is not None:
                        fallback = 30 if status == 429 else 5
                        self._cooldown(max(1, min(86400, delay_hint)) if delay_hint is not None else fallback,
                                       429 if status == 429 else 503)
                    elif attempt < 2:
                        delay = max(0.5 * 2 ** attempt, delay_hint or 0)
                        if delay <= 8:
                            sleep(delay)
                            continue
                if status == 429:
                    raise GroqError("Groq rate limit reached. Try again later.", 429) from None
                raise GroqError("Groq did not accept or complete the configured request.", 502) from None
            except (URLError, TimeoutError, OSError):
                # A POST may have been accepted before the transport failed.
                if payload is None and attempt < 2:
                    sleep(0.5 * 2 ** attempt)
                    continue
                if body is not None:
                    self._cooldown(5, 503)
                raise GroqError("Could not reach Groq within the configured timeout.") from None
            except (ValueError, RecursionError, HTTPException):  # Unreadable, endlessly nested or cut reply.
                raise GroqError("Groq returned invalid JSON.", 502) from None

    def models(self):
        result = self.request("/models")
        rows = result.get("data") if isinstance(result, dict) else None
        if not isinstance(rows, list) or not all(
            isinstance(row, dict) and isinstance(row.get("id"), str) for row in rows
        ):
            raise GroqError("Groq returned an invalid model inventory.", 502)
        return {row["id"] for row in rows if row.get("active", True) is True}

    def complete(self, model, messages, output_tokens, *, schema=None):
        format_ = {"type": "json_object"} if schema is None else {"type": "json_schema", "json_schema": {
            "name": "maintenance_reply", "strict": True, "schema": schema}}
        payload = self.request("/chat/completions", {
            "model": model, "messages": messages, "temperature": 0,
            "max_completion_tokens": output_tokens, "response_format": format_,
            **({"reasoning_effort": "low", "include_reasoning": False} if schema is not None else {}),
        })
        try:
            choice = payload["choices"][0]
            content = choice["message"]["content"]
            if choice["finish_reason"] != "stop" or not isinstance(content, str) or not content.strip():
                raise ValueError("Incomplete completion")
        except (KeyError, IndexError, TypeError, ValueError):
            raise GroqError("Groq did not return a complete structured answer.", 502) from None
        return content


class GroqModel:
    is_local = False
    provider = "Groq"

    def __init__(self, client, model):
        self.client = client
        self.model = model

    def generate(self, messages):
        return self.client.complete(self.model, messages, 360)

    def generate_structured(self, messages, schema, max_tokens):
        # The reasoning of the model counts in its output, so a short answer still needs room.
        return self.client.complete(self.model, messages, max(768, max_tokens), schema=schema)


def configure_groq():
    key = os.getenv("GROQ_API_KEY", "").strip()
    requested = {kind: os.getenv(f"GROQ_{kind.upper()}_MODEL", "").strip() for kind in ("text", "vision")}
    status = {kind: {"provider": "Groq", "model": identifier or None,
                     "state": "CREDENTIALS_MISSING" if not key else "MODEL_NOT_CONFIGURED"}
              for kind, identifier in requested.items()}
    if not key or not any(requested.values()):
        return {}, status
    try:
        client = GroqClient(key, float(os.getenv("GROQ_TIMEOUT_SECONDS", "20")))
        available = client.models()
    except (GroqError, ValueError) as exc:
        for kind, identifier in requested.items():
            if identifier:
                status[kind].update(state="PROVIDER_UNAVAILABLE", detail=str(exc))
        return {}, status
    models = {}
    for kind, identifier in requested.items():
        if identifier in available:
            status[kind]["state"] = "MODEL_AVAILABLE"
            models[kind] = GroqModel(client, identifier)
        elif identifier:
            status[kind]["state"] = "MODEL_NOT_AVAILABLE_TO_ACCOUNT"
    return models, status


if __name__ == "__main__":
    try:
        identifiers = GroqClient(os.getenv("GROQ_API_KEY", "").strip()).models()
        print("\n".join(sorted(identifiers)))
    except (ValueError, GroqError) as exc:
        raise SystemExit(str(exc)) from None
