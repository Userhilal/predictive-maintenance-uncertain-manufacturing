"""Exercise retrieval contracts with software-only text fixtures."""
import pytest

from src.rag.index import HybridLexicalIndex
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
