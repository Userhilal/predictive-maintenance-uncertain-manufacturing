"""SIMULATED software fixtures for complementary retrieval and metric integrity."""
from types import SimpleNamespace

from src.rag.round2 import expand_query, page_groups
from scripts.compare_rag_round2 import ndcg
from src.rag.round2 import Round2Documents
from src.rag import multilingual
import pytest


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


@pytest.fixture
def contextual_service(monkeypatch):
    chunks = [dict(row("a", 1), title="Fixture", source_reference="https://example.org/fixture", license="software fixture"),
              dict(row("b", 1), title="Fixture", source_reference="https://example.org/fixture", license="software fixture")]
    chunks[1]["text"] = "alignment measurements"
    class Baseline:
        sources, guidance, vocabulary, index = [], {}, {"motor", "alignment"}, None
        def query(self, question):
            return {"status": "INSUFFICIENT_EVIDENCE", "answer": "fixture", "evidence": [], "citations": []}
    class Dense:
        def __init__(self):
            self.chunks, self.calls, self.score = chunks, 0, -.5
            self.client = SimpleNamespace(runtime={}, request=lambda value: {"scores": [self.score]})
        def search(self, question, top_k):
            self.calls += 1
            return [dict(c, dense_score=.9) for c in self.chunks]
    dense = Dense()
    monkeypatch.setattr(multilingual, "model_fingerprints", lambda *a: {"fixture": "sha"})
    monkeypatch.setattr("src.rag.round2.bm25", lambda *a: chunks)
    config = {"strategy": "context", "method": "hybrid_rerank", "preserve_english": False, "candidates": 10,
              "rrf_constant": 60, "minimum_dense_score": .75, "minimum_rerank_score": -1.,
              "reranker_sha256": {"fixture": "sha"}, "index": "fixture", "page_candidates": 2, "support_margin": 2}
    return Round2Documents(Baseline(), dense, config), dense


def test_query_gate_retains_complements_as_their_own_exact_citations(contextual_service):
    service, _ = contextual_service
    answer = service.query("Comment vérifier le moteur ?")
    assert [r["chunk_id"] for r in answer["evidence"]] == ["a", "b"]
    assert answer["evidence"][1]["snippet"].strip("…") == "alignment measurements"


def test_failed_query_gate_refuses_even_with_high_dense_scores(contextual_service):
    service, dense = contextual_service
    dense.score = -3
    result = service.query("Comment vérifier le moteur ?")
    assert result["status"] == "INSUFFICIENT_EVIDENCE" and result["evidence"] == []


def test_english_rescue_uses_the_candidate_instead_of_forcing_lexical(contextual_service):
    service, dense = contextual_service
    assert service.query("How is motor alignment checked?")["evidence"]
    assert dense.calls == 1
