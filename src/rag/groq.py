"""Bounded Groq requests and account-specific model discovery."""
import json
import math
import os
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from .llm import NoRedirect

BASE_URL = "https://api.groq.com/openai/v1"
MAX_REPLY_BYTES = 1024 * 1024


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

    def _limits(self, headers):
        # Only numeric quota headers, never arbitrary provider content or credentials.
        for name in ("x-ratelimit-limit-requests", "x-ratelimit-limit-tokens",
                     "x-ratelimit-remaining-requests", "x-ratelimit-remaining-tokens"):
            value = headers.get(name, "")
            if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 16:
                self.observed_limits[name] = int(value)

    def request(self, path, payload=None):
        body = json.dumps(payload, allow_nan=False).encode() if payload is not None else None
        request = Request(BASE_URL + path, data=body, headers={
            "Authorization": "Bearer " + self._key, "Content-Type": "application/json", "User-Agent": "MaintenanceLab/1.0",
        })
        for attempt in range(3):
            try:
                with self._opener.open(request, timeout=self.timeout) as response:
                    self._limits(getattr(response, "headers", {}))
                    data = response.read(MAX_REPLY_BYTES + 1)
                if len(data) > MAX_REPLY_BYTES:
                    raise GroqError("Groq returned an oversized response.", 502)
                return json.loads(data)
            except HTTPError as exc:
                status = exc.code
                self._limits(exc.headers)
                retry_after = exc.headers.get("Retry-After", "")
                exc.close()
                if status in (401, 403):
                    raise GroqError("Groq rejected the configured credentials or permissions.") from None
                if status in (429, 502, 503, 504) and attempt < 2:
                    delay = 0.5 * 2 ** attempt
                    try:
                        delay = max(delay, float(retry_after))
                    except ValueError:
                        pass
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
                raise GroqError("Could not reach Groq within the configured timeout.") from None
            except (ValueError, UnicodeError):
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
        request = {
            "model": model, "messages": messages, "temperature": 0,
            "max_completion_tokens": output_tokens, "response_format": {"type": "json_object"},
        }
        if schema is not None:
            request["response_format"] = {"type": "json_schema", "json_schema": {
                "name": "maintenance_agent", "strict": True, "schema": schema}}
        payload = self.request("/chat/completions", request)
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
