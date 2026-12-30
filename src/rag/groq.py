"""Bounded Groq requests and account-specific model discovery."""
import base64
import io
import json
import math
import os
from datetime import datetime, timezone
from http.client import HTTPException
from secrets import choice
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
            raise ValueError("La clé Groq est absente ou mal copiée.")
        if not math.isfinite(timeout) or not 1 <= timeout <= 90:
            raise ValueError("GROQ_TIMEOUT_SECONDS doit être compris entre 1 et 90.")
        self._key = key
        self.timeout = timeout
        self._opener = build_opener(NoRedirect())
        self.observed_limits = {}
        self._blocked = {}  # A spent quota pauses its own model. Any other error, kept under None, pauses them all.

    def cooling_down(self, model=None):
        """The status of the pause that applies to this model, or 0."""
        now = monotonic()
        return next((status for key in (model, None) for until, status in [self._blocked.get(key, (0.0, 0))] if now < until), 0)

    def _cooldown(self, seconds, status, model=None):
        self._blocked[model if status == 429 else None] = monotonic() + seconds, status

    def _limits(self, headers):
        if headers is not None:
            self.observed_limits = {key: int(value) for key in QUOTA_HEADERS
                          if (value := headers.get(key, "")).isascii() and value.isdigit() and len(value) <= 12}

    def request(self, path, payload=None):
        body = json.dumps(payload, allow_nan=False).encode() if payload is not None else None
        model = payload.get("model") if isinstance(payload, dict) else None
        self.observed_limits = {}  # The quota of another model is never shown for this one.
        if body is not None and (blocked := self.cooling_down(model)):
            raise GroqError("Quota gratuit Groq atteint. Réessayez plus tard." if blocked == 429 else
                            "Groq est en pause après une erreur. Réessayez dans une minute.", blocked)
        request = Request(BASE_URL + path, data=body, headers={
            "Authorization": "Bearer " + self._key, "Content-Type": "application/json", "User-Agent": "MaintenanceLab/1.0",
        })
        for attempt in range(3):
            try:
                with self._opener.open(request, timeout=self.timeout) as response:
                    self._limits(getattr(response, "headers", None))
                    data = response.read(MAX_REPLY_BYTES + 1)
                if len(data) > MAX_REPLY_BYTES:
                    raise GroqError("La réponse de Groq est trop longue.", 502)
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
                    raise GroqError("Groq a refusé la clé ou ses droits d'accès.") from None
                if status in (429, 502, 503, 504):
                    if body is not None:
                        fallback = 30 if status == 429 else 5
                        self._cooldown(max(1, min(86400, delay_hint)) if delay_hint is not None else fallback,
                                       429 if status == 429 else 503, model)
                    elif attempt < 2:
                        delay = max(0.5 * 2 ** attempt, delay_hint or 0)
                        if delay <= 8:
                            sleep(delay)
                            continue
                if status == 429:
                    raise GroqError("Quota gratuit Groq atteint. Réessayez plus tard.", 429) from None
                raise GroqError("Groq n'a pas accepté ou terminé la demande.", 502) from None
            except (URLError, TimeoutError, OSError):
                # A POST may have been accepted before the transport failed.
                if payload is None and attempt < 2:
                    sleep(0.5 * 2 ** attempt)
                    continue
                if body is not None:
                    self._cooldown(5, 503)
                raise GroqError("Groq n'a pas répondu dans le délai prévu.") from None
            except (ValueError, RecursionError, HTTPException):  # Unreadable, endlessly nested or cut reply.
                raise GroqError("La réponse de Groq est illisible.", 502) from None

    def models(self):
        result = self.request("/models")
        rows = result.get("data") if isinstance(result, dict) else None
        if not isinstance(rows, list) or not all(
            isinstance(row, dict) and isinstance(row.get("id"), str) for row in rows
        ):
            raise GroqError("La liste des modèles de Groq est illisible.", 502)
        return {row["id"] for row in rows if row.get("active", True) is True}

    def complete(self, model, messages, output_tokens, *, schema):
        # Only the GPT-OSS models guarantee the schema. Every caller checks the reply again.
        strict = model.startswith("openai/gpt-oss")
        reasoning = ({"reasoning_effort": "low", "include_reasoning": False} if strict else
                     {"reasoning_effort": "none"} if model.startswith("qwen/") else {})
        payload = self.request("/chat/completions", {
            "model": model, "messages": messages, "temperature": 0,
            "max_completion_tokens": output_tokens, "response_format": {"type": "json_schema", "json_schema": {"name": "maintenance_reply", "strict": strict, "schema": schema}},
            **reasoning})
        try:
            choice = payload["choices"][0]
            content = choice["message"]["content"]
            if choice["finish_reason"] != "stop" or not isinstance(content, str) or not content.strip():
                raise ValueError("Incomplete completion")
        except (KeyError, IndexError, TypeError, ValueError):
            raise GroqError("Groq n'a pas renvoyé de réponse complète.", 502) from None
        return content


class GroqModel:
    """One model for one use. The uses of a model share what its last real request showed."""
    is_local = False
    provider = "Groq"

    def __init__(self, client, model, seen=None):
        self.client, self.model = client, model
        self.seen = {"replied_utc": None, "problem": None, "limits": {}} if seen is None else seen
        self.answers, self.answered_utc = 0, None

    def another_use(self):
        return GroqModel(self.client, self.model, self.seen)

    def generate_structured(self, messages, schema, max_tokens):
        try:
            # The reasoning of the model counts in its output, so a short answer still needs room.
            reply = self.client.complete(self.model, messages, max(768, max_tokens), schema=schema)
        except GroqError as exc:
            self.seen["problem"] = str(exc)
            raise
        finally:
            self.seen["limits"] = dict(getattr(self.client, "observed_limits", {})) or self.seen["limits"]
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.seen.update(replied_utc=now, problem=None)
        self.answers, self.answered_utc = self.answers + 1, now
        return reply

    def status(self):
        """OPERATIONAL needs a real reply since the server started. Being in the account's list is only CONFIGURED."""
        return {"provider": "Groq", "model": self.model, "answers": self.answers, "answered_utc": self.answered_utc, **self.seen,
                "state": "FAILING" if self.seen["problem"] else "OPERATIONAL" if self.seen["replied_utc"] else "CONFIGURED"}


def configure_groq():
    key = os.getenv("GROQ_API_KEY", "").strip()
    requested = {kind: os.getenv(f"GROQ_{kind.upper()}_MODEL", "").strip() for kind in ("text", "vision")}
    free = os.getenv("GROQ_FREE_ACCOUNT_VERIFIED") == "1"  # Stated by the owner of the account. No program can check it.
    status = {kind: {"provider": "Groq", "model": identifier or None,
                     "state": "CREDENTIALS_MISSING" if not key else "MODEL_NOT_CONFIGURED" if not identifier else "FREE_PLAN_NOT_CONFIRMED"}
              for kind, identifier in requested.items()}
    if not key or not free or not any(requested.values()):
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


class Services:
    """The uses of Groq in the application, with what really happened since the server started."""
    USES = {"agent": ("text", "GROQ_ALLOW_AGENT"), "documents": ("text", "GROQ_ALLOW_PUBLIC_PDF_EXCERPTS"), "vision": ("vision", "GROQ_ALLOW_IMAGE_UPLOADS")}
    PAUSE = 60  # Seconds between two checks. Each one spends the free quota.

    def __init__(self, models=None, status=None):
        status = status or {kind: {"provider": "Groq", "model": None, "state": "CREDENTIALS_MISSING"} for kind in ("text", "vision")}
        self.models, self.absent, self._checked = {}, {}, None
        for use, (kind, permission) in self.USES.items():
            if (models or {}).get(kind) is None:
                self.absent[use] = status[kind]
            elif os.getenv(permission) != "1":
                self.absent[use] = status[kind] | {"state": "NOT_ALLOWED"}
            else:
                self.models[use] = models[kind].another_use()

    def status(self):
        return {use: self.models[use].status() if use in self.models else self.absent[use] for use in self.USES}

    def check(self):
        """One real request per model, with nothing about the user in it."""
        if not self.models:
            raise ValueError("Groq n'est pas configuré sur ce poste.")
        if self._checked is not None and monotonic() - self._checked < self.PAUSE:
            raise GroqError("Une vérification vient d'être faite. Attendez une minute.", 429)
        self._checked = monotonic()
        for model in {id(row.seen): row for row in self.models.values()}.values():
            probe = model.another_use()
            try:
                right = _reads_colour(probe) if model is self.models.get("vision") else _adds(probe)
                if not right:
                    model.seen["problem"] = "Le modèle a répondu, mais sa réponse au contrôle est fausse."
            except GroqError:
                pass  # Already in the state of the model.
            except (ValueError, KeyError, TypeError, RecursionError):
                model.seen["problem"] = "Le modèle a répondu dans un format inattendu."
        return self.status()


def _one(name, rule):
    return {"type": "object", "additionalProperties": False, "required": [name], "properties": {name: rule}}


def _adds(model):
    first, second = choice(range(10, 50)), choice(range(10, 50))
    reply = model.generate_structured([{"role": "user", "content": f"Calcule {first} + {second}. Réponds en JSON avec la clé total."}],
                                      _one("total", {"type": "integer"}), 64)
    return json.loads(reply)["total"] == first + second


def _reads_colour(model):
    """A plain square drawn here, with a random colour: only a model that really receives the picture can name it."""
    from PIL import Image
    colours = {"rouge": (214, 40, 40), "vert": (40, 160, 70), "bleu": (40, 80, 210), "jaune": (245, 210, 40)}
    name, output = choice(list(colours)), io.BytesIO()
    Image.new("RGB", (128, 128), colours[name]).save(output, "PNG")
    reply = model.generate_structured([{"role": "user", "content": [
        {"type": "text", "text": "Quelle est la couleur de ce carré ? Réponds en JSON avec la clé couleur : rouge, vert, bleu ou jaune."},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(output.getvalue()).decode()}}]}],
        _one("couleur", {"type": "string", "enum": list(colours)}), 64)
    return json.loads(reply)["couleur"] == name


if __name__ == "__main__":
    try:
        identifiers = GroqClient(os.getenv("GROQ_API_KEY", "").strip()).models()
        print("\n".join(sorted(identifiers)))
    except (ValueError, GroqError) as exc:
        raise SystemExit(str(exc)) from None
