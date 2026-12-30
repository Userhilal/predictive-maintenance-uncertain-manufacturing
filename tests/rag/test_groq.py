import base64
import io
import json
import re
from http.client import BadStatusLine, IncompleteRead
from urllib.error import HTTPError

import pytest

from src.rag import groq
from src.rag.grounded_groq import grounded_answer, original_quote
from src.rag.scania import DEFAULT_INDEX, ScaniaDocuments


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
    with pytest.raises(groq.GroqError, match="refusé la clé"):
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
    with pytest.raises(groq.GroqError, match="délai") as error:
        client.complete("example", [], 32, schema={})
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
    assert client.complete("openai/gpt-oss-20b", [], 512, schema={"type": "object"}) == "{}"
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
        client.complete("test", [], 32, schema={})
    assert limited.value.status == 429
    clock[0] = 19
    with pytest.raises(groq.GroqError) as cooling:
        client.complete("test", [], 32, schema={})
    assert cooling.value.status == 429 and len(calls) == 1
    clock[0] = 20
    assert client.complete("test", [], 32, schema={}) == "{}" and len(calls) == 2


def test_a_spent_quota_pauses_only_its_own_model(monkeypatch):
    """Seen on 2026-12-30: the text quota was at zero and the picture description, with its own quota, was refused too."""
    client = groq.GroqClient("software-fixture")

    def response(request, **kwargs):
        if json.loads(request.data)["model"] == "text":
            raise HTTPError("", 429, "", {"Retry-After": "600", "x-ratelimit-remaining-requests": "0"}, None)
        return io.BytesIO(b'{"choices":[{"finish_reason":"stop","message":{"content":"{}"}}]}')

    monkeypatch.setattr(client._opener, "open", response)
    with pytest.raises(groq.GroqError):
        client.complete("text", [], 32, schema={})
    assert client.observed_limits == {"x-ratelimit-remaining-requests": 0}
    assert client.complete("picture", [], 32, schema={}) == "{}" and client.observed_limits == {}
    with pytest.raises(groq.GroqError, match="Quota gratuit") as paused:
        client.complete("text", [], 32, schema={})
    assert paused.value.status == 429


def test_config_marks_unlisted_model_and_invalid_completion(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "software-secret-fixture")
    monkeypatch.setenv("GROQ_TEXT_MODEL", "available")
    monkeypatch.setenv("GROQ_VISION_MODEL", "absent")
    monkeypatch.delenv("GROQ_FREE_ACCOUNT_VERIFIED", raising=False)
    monkeypatch.setattr(groq.GroqClient, "models", lambda self: pytest.fail("Nothing is sent before the free plan is confirmed"))
    assert groq.configure_groq()[1]["text"]["state"] == "FREE_PLAN_NOT_CONFIRMED"
    monkeypatch.setenv("GROQ_FREE_ACCOUNT_VERIFIED", "1")
    monkeypatch.setattr(groq.GroqClient, "models", lambda self: {"available"})
    models, status = groq.configure_groq()
    assert set(models) == {"text"}
    assert status["vision"]["state"] == "MODEL_NOT_AVAILABLE_TO_ACCOUNT"
    monkeypatch.setattr(models["text"].client, "request",
                        lambda *args: {"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]})
    with pytest.raises(groq.GroqError, match="complète"):
        models["text"].generate_structured([], {}, 10)


def test_exact_quotation_required_and_private_excerpt_never_sent():
    class FixtureModel:
        calls = 0
        quotes = ["This is the actual fixture passage."]
        answerable = True

        def generate_structured(self, messages, schema, max_tokens):
            self.calls += 1
            return json.dumps({"answerable": self.answerable, "claims": [{"text": f"Statement {i}.", "source": "S1", "quote": quote} for i, quote in enumerate(self.quotes)]})

    model = FixtureModel()
    row = {"chunk_id": "id", "title": "Fixture", "source_reference": "reference", "page": 2,
           "license": "fixture", "text": model.quotes[0], "confidentiality": "PUBLIC",
           "remote_processing_allowed": True}
    assert grounded_answer("Question?", [row], model, False)[1][0]["page"] == 2
    model.quotes.append("This sentence was never retrieved.")
    answer, citations, removed = grounded_answer("Question?", [row], model, False)
    assert (answer, len(citations), removed) == ("Statement 0.", 1, 1)  # The other claim is dropped, not shown.
    model.answerable = False
    assert grounded_answer("Question?", [row], model, False) == ("", [], 0)
    model.quotes, model.answerable = model.quotes[1:], True
    with pytest.raises(ValueError, match="quotation"):
        grounded_answer("Question?", [row], model, False)
    with pytest.raises(PermissionError):
        grounded_answer("Question?", [row | {"remote_processing_allowed": False}], model, False)
    assert model.calls == 4


def test_vision_model_gets_no_strict_schema_and_no_hidden_reasoning(monkeypatch):
    client, sent = groq.GroqClient("software-fixture"), []
    monkeypatch.setattr(client, "request", lambda path, body: sent.append(body) or {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]})
    client.complete("qwen/qwen3.8-27b", [], 100, schema={})
    assert sent[0]["reasoning_effort"] == "none" and sent[0]["response_format"]["json_schema"]["strict"] is False and "include_reasoning" not in sent[0]


class Provider:
    """SIMULATED provider: it answers the checks of `Services`, right or wrong."""
    observed_limits = {"x-ratelimit-limit-requests": 100, "x-ratelimit-remaining-requests": 98}
    wrong = False

    def complete(self, model, messages, tokens, *, schema):
        if self.wrong is None:
            raise groq.GroqError("Quota gratuit Groq atteint. Réessayez plus tard.", 429)
        if model == "eye":
            from PIL import Image
            url = messages[0]["content"][1]["image_url"]["url"]
            red, green, blue = Image.open(io.BytesIO(base64.b64decode(url.partition(",")[2]))).getpixel((5, 5))
            name = "jaune" if red > 200 and green > 200 else "rouge" if red > 200 else "vert" if green > blue else "bleu"
            return json.dumps({"couleur": name})
        first, second = map(int, re.findall(r"\d+", messages[0]["content"])[:2])
        return json.dumps({"total": first + second + self.wrong})


def test_a_service_is_operational_only_after_a_real_reply(monkeypatch):
    for name in ("GROQ_ALLOW_AGENT", "GROQ_ALLOW_PUBLIC_PDF_EXCERPTS", "GROQ_ALLOW_IMAGE_UPLOADS"):
        monkeypatch.setenv(name, "1")
    clock, provider = [0], Provider()
    monkeypatch.setattr(groq, "monotonic", lambda: clock[0])
    listed = {kind: {"provider": "Groq", "model": kind, "state": "MODEL_AVAILABLE"} for kind in ("text", "vision")}
    services = groq.Services({"text": groq.GroqModel(provider, "mind"), "vision": groq.GroqModel(provider, "eye")}, listed)
    states = lambda: {use: row["state"] for use, row in services.status().items()}  # noqa: E731
    assert states() == dict.fromkeys(("agent", "documents", "vision"), "CONFIGURED")
    services.check()
    assert states() == dict.fromkeys(("agent", "documents", "vision"), "OPERATIONAL")
    row = services.status()["documents"]
    assert row["answers"] == 0 and row["limits"]["x-ratelimit-remaining-requests"] == 98  # The check is not a served request.
    with pytest.raises(groq.GroqError, match="minute"):
        services.check()
    clock[0], provider.wrong = 61, True
    assert services.check()["agent"]["state"] == "FAILING" and states()["vision"] == "OPERATIONAL"
    clock[0], provider.wrong = 122, None
    assert "Quota" in services.check()["vision"]["problem"] and states()["vision"] == "FAILING"
    monkeypatch.setenv("GROQ_ALLOW_IMAGE_UPLOADS", "0")
    assert groq.Services(services.models and {"vision": services.models["vision"]}, listed).status()["vision"]["state"] == "NOT_ALLOWED"
    assert {row["state"] for row in groq.Services().status().values()} == {"CREDENTIALS_MISSING"}


@pytest.mark.skipif(not DEFAULT_INDEX.exists(), reason="the fleet document index is not built locally")
def test_french_question_is_translated_for_the_search_only_with_consent():
    """Found with the real model: it received a page without the answer, because the French words were searched in English papers."""
    class Translator:
        """SIMULATED model."""
        provider, model, calls = "Groq", "simulated", 0
        query = "How many vehicles are in the training set?"

        def generate_structured(self, messages, schema, max_tokens):
            self.calls += 1
            if "query" in schema["properties"]:
                if self.query is None:
                    raise groq.GroqError("Simulated failure.")
                return json.dumps({"query": self.query})
            self.passages = " ".join(row["passage"] for row in json.loads(messages[1]["content"])["evidence"])
            return '{"answerable": false, "claims": []}'

    model = Translator()
    documents, question = ScaniaDocuments(llm=model, allow_cloud=True), "Combien de véhicules contient le jeu d'entraînement ?"
    local = documents.query(question, use_cloud=False)
    assert model.calls == 0 and "translated_query" not in local
    assert documents.query(question)["translated_query"] == model.query and "23550" in model.passages
    model.query = "What is the purchase price of a truck?"
    assert documents.query(question)["status"] == "INSUFFICIENT_EVIDENCE" and model.calls == 3  # Nothing more is sent.
    model.query = None
    assert documents.query(question)["evidence"] == local["evidence"]


def test_quotation_is_shown_as_the_paper_wrote_it_and_no_word_may_change():
    """Found with the real model: right quotations were refused for a dash, a capital letter or an ellipsis."""
    passage = "Using PCA and t-SNE\ntechniques, the \u201cvalidation\u201d data is shown in two dimensions."
    shown = 'Using PCA and t-SNE techniques, the \u201cvalidation\u201d data'
    assert original_quote('\u2026using PCA and t\u2011SNE techniques, the "validation" data', passage) == shown
    for wrong in ("Using PCA and UMAP techniques, the data", "Using PCA and t-SNE techniques, the test data", "PCA and t-SNE", "\u2026" * 30):
        assert original_quote(wrong, passage) is None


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
