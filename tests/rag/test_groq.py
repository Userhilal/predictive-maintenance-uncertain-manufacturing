import io
import json
from http.client import BadStatusLine, IncompleteRead
from urllib.error import HTTPError

import pytest

from src.rag import groq
from src.rag.grounded_groq import grounded_answer


def test_retry_after_and_no_retry_on_auth_failure(monkeypatch):
    calls = []
    responses = [HTTPError("", 429, "", {"Retry-After": "2"}, None),
                 io.BytesIO(b'{"data":[{"id":"text-model","active":true}]}')]
    client = groq.GroqClient("software-fixture")

    def open_response(request, timeout):
        assert request.full_url == groq.BASE_URL + "/models"
        assert request.get_header("User-agent") == "MaintenanceLab/1.0"
        item = responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(client._opener, "open", open_response)
    monkeypatch.setattr(groq, "sleep", calls.append)
    assert client.models() == {"text-model"}
    assert calls == [2]
    responses.append(HTTPError("", 401, "", {}, None))
    with pytest.raises(groq.GroqError, match="credentials"):
        client.models()
    assert calls == [2]


def test_timeout_never_retries_post_or_leaks_provider_detail(monkeypatch):
    client = groq.GroqClient("software-secret-fixture")
    count = 0

    def timeout(*args, **kwargs):
        nonlocal count
        count += 1
        raise TimeoutError("software-secret-fixture")

    monkeypatch.setattr(client._opener, "open", timeout)
    with pytest.raises(groq.GroqError, match="timeout") as error:
        client.complete("example", [], 32)
    assert count == 1
    assert "software-secret-fixture" not in str(error.value)


def test_structured_request_collects_only_numeric_quota_headers(monkeypatch):
    client = groq.GroqClient("software-secret-fixture")

    def response(request, timeout):
        body = json.loads(request.data)
        assert body["response_format"]["json_schema"]["strict"] is True and body["reasoning_effort"] == "low"
        reply = io.BytesIO(b'{"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}')
        reply.headers = {"x-ratelimit-limit-requests": "100", "x-ratelimit-remaining-requests": "99",
                         "x-ratelimit-limit-tokens": "8000", "x-ratelimit-remaining-tokens": "unexpected",
                         "x-other": "software-secret-fixture"}
        return reply

    monkeypatch.setattr(client._opener, "open", response)
    assert client.complete("software-model", [], 512, schema={"type": "object"}) == "{}"
    assert client.observed_limits == {"x-ratelimit-limit-requests": 100, "x-ratelimit-remaining-requests": 99,
                            "x-ratelimit-limit-tokens": 8000}


def test_completion_respects_retry_after_without_sending_again(monkeypatch):
    client, clock, calls = groq.GroqClient("software-fixture"), [0], []
    monkeypatch.setattr(groq, "monotonic", lambda: clock[0])

    def response(*args, **kwargs):
        calls.append(True)
        if len(calls) == 1:
            raise HTTPError("", 429, "", {"Retry-After": "20"}, None)
        return io.BytesIO(b'{"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}')

    monkeypatch.setattr(client._opener, "open", response)
    with pytest.raises(groq.GroqError) as limited:
        client.complete("test", [], 32)
    assert limited.value.status == 429
    clock[0] = 19
    with pytest.raises(groq.GroqError) as cooling:
        client.complete("test", [], 32)
    assert cooling.value.status == 429 and len(calls) == 1
    clock[0] = 20
    assert client.complete("test", [], 32) == "{}" and len(calls) == 2


def test_config_marks_unlisted_model_and_invalid_completion(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "software-secret-fixture")
    monkeypatch.setenv("GROQ_TEXT_MODEL", "available")
    monkeypatch.setenv("GROQ_VISION_MODEL", "absent")
    monkeypatch.setattr(groq.GroqClient, "models", lambda self: {"available"})
    models, status = groq.configure_groq()
    assert set(models) == {"text"}
    assert status["vision"]["state"] == "MODEL_NOT_AVAILABLE_TO_ACCOUNT"
    monkeypatch.setattr(models["text"].client, "request",
                        lambda *args: {"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]})
    with pytest.raises(groq.GroqError, match="complete structured"):
        models["text"].generate([])


def test_exact_quotation_required_and_private_excerpt_never_sent():
    class FixtureModel:
        calls = 0
        quote = "This is the actual fixture passage."

        def generate(self, messages):
            self.calls += 1
            return json.dumps({"claims": [{"text": "Fixture statement.", "source": "S1", "quote": self.quote}]})

    model = FixtureModel()
    row = {"chunk_id": "id", "title": "Fixture", "source_reference": "reference", "page": 2,
           "license": "fixture", "text": model.quote, "confidentiality": "PUBLIC",
           "remote_processing_allowed": True}
    assert grounded_answer("Question?", [row], model, False)[1][0]["page"] == 2
    model.quote = "This sentence was never retrieved."
    with pytest.raises(ValueError, match="quotation"):
        grounded_answer("Question?", [row], model, False)
    with pytest.raises(PermissionError):
        grounded_answer("Question?", [row | {"remote_processing_allowed": False}], model, False)
    assert model.calls == 2


@pytest.mark.parametrize("reply", [IncompleteRead(b"{"), BadStatusLine("garbage"), b"[" * 200000, b"\xff\xfe", b"[]", b"null",
                                   b'{"choices":[{"finish_reason":"stop","message":null}]}'], ids=lambda reply: type(reply).__name__)
def test_a_broken_reply_is_always_a_groq_error(monkeypatch, reply):
    """Every caller falls back on the local rules after a GroqError. Another exception would stop the request of the user."""
    client = groq.GroqClient("software-fixture")

    class Response(io.BytesIO):
        def read(self, *size):
            if isinstance(reply, Exception):
                raise reply
            return super().read(*size)

    monkeypatch.setattr(client._opener, "open", lambda *args, **kwargs: Response(b"" if isinstance(reply, Exception) else reply))
    with pytest.raises(groq.GroqError) as error:
        client.complete("example", [], 32, schema={})
    assert error.value.status == 502
