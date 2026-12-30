"""Lightweight regression fixtures for the offline reranking rules."""

from types import SimpleNamespace

import pytest

from scripts.evaluate_manufacturing_reranker import pool, reranked_answer, threshold_from_development


def passage(page, label):
    return {"document_id": "d", "page": page, "chunk_id": label, "text": f"Page {page}."}


def test_pool_keeps_only_one_passage_per_page_and_uses_lexical_candidates():
    passages = [passage(1, "a"), passage(2, "b"), passage(1, "c")]
    lexical = passage(3, "d")
    index = SimpleNamespace(chunks=passages, search=lambda *_args, **_kwargs: [lexical, passages[2]])
    documents = SimpleNamespace(index=index)
    assert pool(documents, [0.3, 0.6, 0.7], {"maintenance"}) == [passages[2], passages[1], lexical]


def test_threshold_is_above_highest_unsupported_score_and_fails_without_evidence():
    assert threshold_from_development([[(None, -1.25)], [], [(None, 0.9)]]) == 1.0
    with pytest.raises(ValueError, match="score hors corpus"):
        threshold_from_development([[]])


def test_answer_returns_only_pages_that_meet_frozen_threshold():
    documents = SimpleNamespace(evidence=lambda row, quotation: {"page": row["page"], "snippet": quotation})
    ranked = [(passage(1, "a"), 0.8), (passage(2, "b"), 0.3)]
    assert reranked_answer(documents, ranked, set(), 0.9)["status"] == "INSUFFICIENT_EVIDENCE"
    assert reranked_answer(documents, ranked, set(), 0.8)["evidence"] == [{"page": 1, "snippet": "Page 1."}]
