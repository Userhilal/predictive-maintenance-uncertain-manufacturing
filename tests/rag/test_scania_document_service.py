"""Exercise retrieval contracts with software-only text fixtures."""
import json
import subprocess

import pytest

from src.rag.index import HybridLexicalIndex
from src.rag.pipeline import answer_from_evidence
from src.rag.scania import ScaniaDocuments


@pytest.fixture
def documents():
    service = object.__new__(ScaniaDocuments)
    service.llm = None
    service.index = HybridLexicalIndex([{
        "chunk_id": "fixture", "title": "Software fixture", "source_reference": "fixture",
        "page": 2, "license": "fixture", "text": "Sporadic histogram readings have numbered bins.",
    }])
    return service


def test_search_reports_exact_fixture_page_and_no_generated_citations(documents):
    result = documents.query("Which histogram bins are included?")
    assert result["status"] == "EVIDENCE_ONLY"
    assert result["citations"] == []
    assert result["evidence"][0]["page"] == 2
    assert "histogram" in result["evidence"][0]["snippet"]


def test_unrelated_question_refuses_instead_of_returning_stop_word_hits(documents):
    assert documents.query("What is the purchase price?") == {
        "status": "INSUFFICIENT_EVIDENCE",
        "answer": "No relevant evidence was retrieved from the two approved PDFs.",
        "citations": [], "evidence": [],
    }


@pytest.mark.parametrize("question", [None, "", "a" * 601])
def test_invalid_questions_rejected(documents, question):
    with pytest.raises(ValueError, match="1–600"):
        documents.query(question)


def test_invalid_metadata_filter_rejected_without_lookup(documents):
    with pytest.raises(ValueError, match="approved SCANIA PDF"):
        documents.query("Histogram bins", document=["wrong shape"])
    with pytest.raises(ValueError, match="physical PDF page"):
        documents.query("Histogram bins", page=True)


def test_compact_model_citation_resolves_to_immutable_chunk_id():
    class FixtureLLM:
        is_local = True

        def generate(self, messages):
            evidence = json.loads(messages[-1]["content"])["evidence"]
            assert evidence[0]["chunk_id"] == "S1"
            return '{"status":"ANSWERED","answer":"Software fixture.","citation_ids":["S1"]}'

    row = dict(
        chunk_id="f" * 64, title="Fixture", source_reference="fixture", source_owner="fixture",
        document_version="fixture", page=3, text="Fixture", extraction_method="PDF_TEXT",
        content_sha256="0" * 64, license="fixture", rights_status="APPROVED", rights_evidence="fixture",
    )
    result = answer_from_evidence("Fixture?", [row], FixtureLLM(), compact_ids=True)
    assert result["citations"][0]["page"] == 3
    assert result["citations"][0]["chunk_id"] == "f" * 64


@pytest.mark.parametrize("name", ["scania_rag_sources.json", "manufacturing_rag_sources.json"])
def test_source_manifests_keep_their_line_endings(name):
    # The local index stores the hash of this file. A Windows checkout must not change it.
    from src.integration.evidence import ROOT
    path = f"configs/{name}"
    assert b"\r" not in (ROOT / path).read_bytes()
    assert subprocess.check_output(["git", "check-attr", "eol", path], cwd=ROOT, text=True).strip().endswith("eol: lf")
