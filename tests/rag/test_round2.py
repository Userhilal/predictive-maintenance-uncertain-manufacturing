"""SIMULATED software fixtures for complementary retrieval and metric integrity."""
from types import SimpleNamespace

from src.rag.round2 import expand_query, page_groups
from scripts.compare_rag_round2 import ndcg


def row(key, page, document="fixture"):
    return {"chunk_id": key, "page": page, "document_id": document, "text": "motor winding inspection"}


def test_complements_never_cross_page_or_document_boundaries():
    chunks = [row("a", 1), row("b", 1), row("c", 2), row("d", 1, "other")]
    groups = page_groups([chunks[0], chunks[2]], chunks, limit=2)
    assert [[r["chunk_id"] for r in g] for g in groups] == [["a", "b"], ["c"]]


def test_page_candidate_budget_and_chunk_identity_are_preserved():
    chunks = [row("a", 1), row("b", 1), row("c", 2)]
    assert len(page_groups(chunks, chunks, limit=1)) == 1
    assert len(page_groups([chunks[0]], chunks, complement=False)[0]) == 1


def test_prf_is_corpus_local_deterministic_and_ignores_existing_terms():
    index = SimpleNamespace(df={"motor": 2, "winding": 3, "inspection": 4}, idf={"motor": 1., "winding": 3., "inspection": 2.})
    query, added = expand_query("motor", [row("a", 1)], index, count=1)
    assert query == "motor winding" and added == ["winding"]


def test_graded_ndcg_and_duplicate_page_budget():
    a, b = ("fixture.pdf", 1), ("fixture.pdf", 2)
    assert ndcg([a, b], {a, b}, {a: 3, b: 1}, 3) == 1
    assert ndcg([b, a], {a, b}, {a: 3, b: 1}, 3) < 1
    assert ndcg([a, a], {a, b}, {a: 3, b: 1}, 2) < 1
