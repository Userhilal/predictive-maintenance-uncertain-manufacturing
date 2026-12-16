import io
import json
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
