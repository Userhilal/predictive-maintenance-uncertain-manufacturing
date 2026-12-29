"""SIMULATED vectors/services test guards and arithmetic, never retrieval quality."""
import json

import numpy as np
import pytest

from scripts.compare_multilingual_rag import metrics
from src.rag import multilingual as module


def test_rrf_does_not_double_count_duplicate_passages_and_breaks_ties():
    assert [r["chunk_id"] for r in module.fuse([{"chunk_id": "b"}, {"chunk_id": "b"}], [{"chunk_id": "a"}])] == ["a", "b"]


def test_metrics_penalize_missing_results_and_count_all_judged_pages():
    rows = [{"document": "fixture.pdf", "page": 2}]
    values = metrics(rows, {("fixture.pdf", i) for i in range(1, 9)}, True, [True])
    assert values["recall_at_5"] == 1 / 8
    assert values["precision_at_5"] == 1 / 5
    assert values["mrr_at_5"] == 1
    assert values["citation_exact"] == 1


class Baseline:
    sources, guidance, vocabulary = [], {}, {"motor", "pump", "alignment"}
    def __init__(self, unknown=False):
        self.unknown = unknown
    def query(self, question):
        if not isinstance(question, str) or not question:
            raise ValueError("Invalid question")
        return {"status": "INSUFFICIENT_EVIDENCE", "citations": [], "evidence": [], "answer": "fixture",
                "unknown_names": ["ZZ777"] if self.unknown else []}
    def status(self):
        return {"retrieval": {}}


def config():
    return {"method": "dense", "preserve_english": True, "index": "software-fixture", "candidates": 20,
            "rrf_constant": 60, "minimum_dense_score": .75, "minimum_rerank_score": 0}


def test_english_and_unknown_machine_codes_never_bypass_lexical_guards():
    class NotCalled:
        def search(self, *a, **k):
            pytest.fail("The encoder must not be called")
    service = module.MultilingualDocuments(Baseline(), NotCalled(), config())
    assert service.query("What is motor warranty?")["retrieval"]["method"] == "lexical"
    guarded = module.MultilingualDocuments(Baseline(True), NotCalled(), config())
    assert guarded.query("Comment entretenir le moteur ZZ777 ?")["evidence"] == []


def test_worker_failure_is_reported_as_degraded_lexical_fallback():
    class Failed:
        def search(self, *a, **k):
            raise TimeoutError("software fixture")
    service = module.MultilingualDocuments(Baseline(), Failed(), config())
    result = service.query("Comment entretenir un moteur ?")
    assert result["retrieval"] == {"method": "lexical", "degraded": True}
    assert result["evidence"] == []
    assert service.status()["retrieval"]["degraded"]


def test_dense_index_refuses_changed_chunk_identity_before_loading_vectors(tmp_path):
    (tmp_path / "manifest.json").write_text(json.dumps({"schema": "manufacturing-e5-index-v1", "chunks_sha256": "old"}), encoding="utf-8")
    with pytest.raises(ValueError, match="passages approuvés"):
        module.DenseIndex(tmp_path, [], "new", None)


def test_dense_index_refuses_invalid_vector_dimensions(tmp_path, monkeypatch):
    from src.rag.ingest import sha256_file
    np.save(tmp_path / "vectors.npy", np.ones((1, 3)), allow_pickle=False)
    np.save(tmp_path / "owners.npy", np.array([0]), allow_pickle=False)
    monkeypatch.setattr(module, "model_fingerprints", lambda *a: {"software-fixture": "digest"})
    manifest = {"schema": "manufacturing-e5-index-v1", "chunks_sha256": "c", "chunk_ids": ["fixture"],
                "worker_sha256": sha256_file(module.ROOT / "src/rag/embedding_worker.py"),
                "model_id": module.MODEL_ID, "model_revision": module.MODEL_REVISION,
                "model_sha256": {"software-fixture": "digest"},
                "files_sha256": {name: sha256_file(tmp_path / name) for name in ("vectors.npy", "owners.npy")}}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="dimensions"):
        module.DenseIndex(tmp_path, [{"chunk_id": "fixture"}], "c", None)


def test_final_judgments_cannot_be_replaced_after_sealing(tmp_path):
    from scripts.compare_multilingual_rag import verify_final
    questions, seal, config_path = (tmp_path / name for name in ("questions.json", "seal.json", "config.json"))
    questions.write_text("changed judgments", encoding="utf-8")
    seal.write_text(json.dumps({"sha256": "unmatched"}), encoding="utf-8")
    with pytest.raises(ValueError, match="judgments have changed"):
        verify_final(config_path, questions, seal)


def test_invalid_gate_configuration_is_not_silently_accepted():
    values = dict(config(), minimum_dense_score=float("nan"))
    with pytest.raises(ValueError, match="configuration"):
        module.MultilingualDocuments(Baseline(), None, values)


def test_explicitly_missing_config_falls_back_with_visible_warning(monkeypatch):
    from src.rag import manufacturing
    monkeypatch.setattr(manufacturing, "ManufacturingDocuments", Baseline)
    monkeypatch.setenv("MANUFACTURING_RAG_CONFIG", "software-fixture-does-not-exist.json")
    engine = manufacturing.from_environment()
    assert engine.status()["retrieval"]["degraded"]
    assert engine.query("What is a pump?")["retrieval_warning"]


def test_bm25_only_candidate_keeps_its_actual_cosine(monkeypatch):
    class DenseFixture:
        chunks = [None] * 6
        def search(self, question, top_k):
            # All six are scored, but the sixth is outside the top-five dense shortlist.
            return [{"chunk_id": str(i), "text": "fixture text", "title": "Fixture", "page": 1,
                     "source_reference": "https://example.org/fixture", "license": "software fixture",
                     "dense_score": .9 - i * .01} for i in range(6)][:top_k]
    baseline = Baseline()
    baseline.index = None
    monkeypatch.setattr(module, "bm25", lambda *a: [DenseFixture().search("", 6)[5]])
    service = module.MultilingualDocuments(baseline, DenseFixture(), dict(config(), method="hybrid", candidates=5))
    result = service.query("Comment entretenir un moteur ?")
    assert "5" in [r["chunk_id"] for r in result["evidence"]]
