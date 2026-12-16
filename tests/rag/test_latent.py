from src.rag.index import HybridLexicalIndex
from src.rag.latent import LatentHybridIndex


def test_latent_fusion_ranks_local_corpus_and_keeps_chunk_provenance():
    rows = [
        {"chunk_id": "a", "text": "histogram counter counts operational occurrences", "page": 1},
        {"chunk_id": "b", "text": "repair censoring survival durations", "page": 2},
        {"chunk_id": "c", "text": "vehicles features histogram bins", "page": 3},
    ]
    index = LatentHybridIndex(HybridLexicalIndex(rows))
    result = index.search("histogram bins", top_k=2)
    assert result[0]["chunk_id"] == "c"
    assert result[0]["page"] == 3
    assert result[0]["hybrid_rrf_score"] > 0
    assert not index.search("unrelated unknown tokens")
    assert LatentHybridIndex(HybridLexicalIndex(rows)).fingerprint == index.fingerprint
