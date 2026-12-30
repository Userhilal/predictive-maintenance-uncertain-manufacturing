"""SIMULATED software fixtures: these tests establish metrics, never model performance."""
from pathlib import Path

import pytest

from scripts import evaluate_manufacturing_rag as evaluation


class Documents:
    sources = [{"title": "Software fixture", "path": "fixture.pdf"}]
    guidance = {}

    def __init__(self, evidence):
        self.evidence = evidence

    def query(self, question):
        return {"evidence": self.evidence if question == "answerable" else []}


def evidence(page, *, chunk=None, snippet="Fixture passage"):
    return {"chunk_id": chunk or str(page), "title": "Software fixture", "page": page, "snippet": snippet}


@pytest.fixture
def corpus(monkeypatch):
    calls = []

    def load(path):
        calls.append(path)
        return ([{"chunk_id": str(page), "title": "Software fixture", "page": page,
                  "text": "Fixture passage"} for page in range(1, 9)], {})

    monkeypatch.setattr(evaluation, "load_chunks", load)
    return calls


def questions(pages):
    return {"answerable": [{"id": "known", "question": "answerable", "pages": {"fixture.pdf": pages}}],
            "unsupported": [{"id": "unknown", "question": "unanswerable"}]}


def test_recall_denominator_includes_every_relevant_page(corpus):
    result = evaluation.evaluate(Documents([evidence(p) for p in range(1, 6)]), questions(list(range(1, 9))), Path("chosen-index"))
    assert result["retrieval"]["page_recall_at_5"] == 0.625
    assert result["retrieval"]["ndcg_at_5"] == 1.0
    assert result["retrieval"]["unsupported_correctly_refused"] == 1
    assert corpus == [Path("chosen-index")]


def test_cutoff_and_duplicate_pages_keep_passage_rank(corpus):
    result = evaluation.evaluate(Documents([evidence(1), evidence(1), evidence(2), evidence(3), evidence(4), evidence(5)]), questions([2, 5]))
    assert result["retrieval"]["page_recall_at_5"] == 0.5
    assert result["retrieval"]["mean_reciprocal_rank_at_5"] == 0.3333
    assert len(result["questions"][0]["returned"]) == 5


def test_citations_reject_wrong_page_unknown_chunk_and_empty_excerpt(corpus):
    rows = [evidence(1), evidence(2, chunk="1"), evidence(3, chunk="missing"), evidence(4, snippet="…"), evidence(5, snippet="Invented text")]
    result = evaluation.evaluate(Documents(rows), questions([1]))
    assert result["citations"]["excerpts_checked"] == 5
    assert result["citations"]["excerpts_found_on_cited_page"] == 1


@pytest.mark.parametrize("items", [[], [{"id": "bad", "question": "answerable", "pages": {}}]])
def test_missing_relevance_judgments_fail_explicitly(corpus, items):
    with pytest.raises(ValueError):
        evaluation.evaluate(Documents([]), {"answerable": items, "unsupported": []})


def test_cli_preserves_existing_report(tmp_path):
    report = tmp_path / "existing.json"
    report.write_text("historical evidence", encoding="utf-8")
    with pytest.raises(SystemExit) as caught:
        evaluation.main(["--output", str(report)])
    assert caught.value.code == 2
    assert report.read_text(encoding="utf-8") == "historical evidence"


def test_a_public_report_holds_no_personal_folder(tmp_path):
    assert evaluation.shown(evaluation.ROOT / "data/index") == "data/index" and evaluation.shown(tmp_path / "index") == "index"
    for path in (evaluation.ROOT / "docs/modeling").glob("*.json"):
        assert "Users\\\\" not in path.read_text(encoding="utf-8"), path.name
