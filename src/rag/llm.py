"""Opt-in OpenAI-compatible LLM client, local endpoint by default."""
from __future__ import annotations

import json
import os
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, new_url):
        return None


class LocalOpenAICompatibleLLM:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        api_key: str | None = None,
        timeout: float = 90.0,
        allow_remote: bool = False,
    ):
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("LLM base_url must be an explicit HTTP(S) endpoint")
        host = parsed.hostname.casefold()
        self.is_local = host in {"localhost", "127.0.0.1", "::1"}
        if not self.is_local and not allow_remote:
            raise PermissionError("Remote LLM endpoints require explicit allow_remote=True")
        if not model or not model.strip():
            raise ValueError("LLM model name is required")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = float(timeout)

    def generate(self, messages: list[dict], *, schema: dict | None = None, max_tokens: int = 220) -> str:
        """Return the reply text. A JSON schema constrains it when the endpoint supports one."""
        url = self.base_url
        if not url.endswith("/chat/completions"):
            url += "/chat/completions"
        body = json.dumps({
            "model": self.model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": max_tokens,
            "stream": False,
            "response_format": {"type": "json_object"} if schema is None else {
                "type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": schema}},
        }).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        request = Request(url, data=body, headers=headers, method="POST")
        try:
            with build_opener(NoRedirect()).open(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError("Configured LLM endpoint failed") from exc
        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("LLM response did not match the chat-completions schema") from exc
        if not isinstance(content, str):
            raise RuntimeError("LLM response content must be text")
        return content


def client_from_environment():
    base_url = os.environ.get("RAG_LLM_BASE_URL", "").strip()
    model = os.environ.get("RAG_LLM_MODEL", "").strip()
    if not base_url or not model:
        raise RuntimeError(
            "Set RAG_LLM_BASE_URL and RAG_LLM_MODEL for a local OpenAI-compatible endpoint"
        )
    api_key = os.environ.get("RAG_LLM_API_KEY") or None
    allow_remote = os.environ.get("RAG_ALLOW_REMOTE_LLM", "").strip() == "1"
    return LocalOpenAICompatibleLLM(
        base_url, model, api_key=api_key, allow_remote=allow_remote
    )
