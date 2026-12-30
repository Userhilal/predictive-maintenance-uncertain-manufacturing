"""Experimental bilingual page-context retrieval; legacy policies stay intact."""
from collections import Counter
import math

import numpy as np

from . import french
from .index import tokenize
from .multilingual import EncoderClient, MultilingualDocuments, bm25, fuse
from .scania import STOP_WORDS


class Round2Client(EncoderClient):
    def __init__(self, timeout=120, quantized=False):
        super().__init__(timeout=timeout, worker_module="src.rag.embedding_worker_v2" if quantized else "src.rag.embedding_worker")


def expand_query(query, ranking, index, count=4):
    """Corpus-local PRF, never a dictionary fitted to exposed evaluation questions."""
    original = set(tokenize(query))
    scores = Counter()
    for row in ranking[:3]:
        counts = Counter(tokenize(row["text"]))
        for term, frequency in counts.items():
            if term.isalpha() and len(term) > 3 and term not in original and term not in STOP_WORDS and index.df.get(term, 0) >= 2:
                scores[term] += (1 + math.log(frequency)) * index.idf.get(term, 0)
    added = sorted(scores, key=lambda term: (-scores[term], term))[:count]
    return " ".join([query, *added]), added


def page_groups(rows, chunks, limit=6, complement=True):
    """Select distinct pages, retaining exact source chunks as citation units."""
    groups = {}
    for row in rows:
        key = row["document_id"], row["page"]
        if key not in groups:
            if len(groups) == limit:
                continue
            groups[key] = []
        if len(groups[key]) < 2:
            groups[key].append(row)
    if complement:
        by_page = {}
        for row in chunks:
            by_page.setdefault((row["document_id"], row["page"]), []).append(row)
        for key, selected in groups.items():
            if len(selected) == 1:
                page = by_page[key]
                i = next(i for i, row in enumerate(page) if row["chunk_id"] == selected[0]["chunk_id"])
                neighbor = i + 1 if i + 1 < len(page) else i - 1
                if neighbor >= 0:
                    selected.append(page[neighbor])
    return list(groups.values())


class Round2Documents(MultilingualDocuments):
    def __init__(self, baseline, dense, config):
        config = dict(config)
        config["method"] = {"bm25": "hybrid", "dense": "dense", "hybrid": "hybrid"}.get(config["strategy"], "hybrid_rerank")
        super().__init__(baseline, dense, config)
        self.strategy = config["strategy"]
        if self.strategy not in ("bm25", "dense", "hybrid", "pointwise", "context"):
            raise ValueError("Unknown round2 strategy.")
        if (type(config.get("page_candidates", 6)) is not int or not 1 <= config.get("page_candidates", 6) <= 10
                or not math.isfinite(config.get("support_margin", 2)) or config.get("support_margin", 2) < 0
                or type(config.get("expansion", False)) is not bool):
            raise ValueError("Invalid context policy.")

    def status(self):
        value = super().status()
        value["retrieval"].update(strategy=self.strategy, bilingual=not self.config["preserve_english"],
                                   quantization=self.dense.client.runtime.get("quantization", "float32") if self.dense else "not_used")
        return value

    def _query(self, question, ideas, snippet, no_recommendation):
        search = " ".join(e for idea in ideas for e in idea) if ideas is not None else question
        lexical = bm25(self.baseline.index, search, self.config["candidates"])
        if self.strategy == "bm25":
            selected = lexical[:5]
            self.last_trace = {"strategy": "bm25", "gate_score": None}
            return {"status": "EVIDENCE_ONLY" if selected else "INSUFFICIENT_EVIDENCE",
                    "answer": "Consultez les pages correspondantes ci-dessous." if selected else no_recommendation,
                    "citations": [], "untranslated": [],
                    "retrieval": {"method": "bm25", "experimental": True, "scores_are_probabilities": False},
                    "evidence": [{field: r[field] for field in ("chunk_id", "title", "source_reference", "page", "license")}
                                 | {"snippet": snippet(r["text"], set(tokenize(search))), "relevance_score": r["bm25_score"]} for r in selected]}
        all_dense = self.dense.search(question, top_k=len(self.dense.chunks))
        scores = {r["chunk_id"]: r["dense_score"] for r in all_dense}
        fused = fuse(lexical, all_dense[:self.config["candidates"]], self.config["candidates"], self.config["rrf_constant"])
        expansion = []
        if self.config.get("expansion"):
            expanded, expansion = expand_query(search, fused, self.baseline.index)
            fused = fuse(fused, bm25(self.baseline.index, expanded, self.config["candidates"]),
                         self.config["candidates"], self.config["rrf_constant"])
        rows = lexical if self.strategy == "bm25" else all_dense[:self.config["candidates"]] if self.strategy == "dense" else fused
        admitted = []
        trace = {"strategy": self.strategy, "expanded_terms": expansion, "gate_score": None,
                 "candidate_chunks": [r["chunk_id"] for r in rows]}
        if self.strategy in ("bm25", "dense", "hybrid"):
            admitted = [dict(r, relevance_score=scores[r["chunk_id"]]) for r in rows
                        if scores[r["chunk_id"]] >= self.config["minimum_dense_score"]][:5]
        elif self.strategy == "pointwise":
            values = self.dense.client.request({"op": "rerank", "question": question, "passages": [r["text"] for r in rows]})["scores"]
            self._check_scores(values, len(rows))
            admitted = [dict(r, relevance_score=float(s)) for s, r in sorted(zip(values, rows), key=lambda pair: (-pair[0], pair[1]["chunk_id"]))
                        if s >= self.config["minimum_rerank_score"] and scores[r["chunk_id"]] >= self.config["minimum_dense_score"]][:5]
            trace["gate_score"] = max(values)
        else:
            groups = page_groups(rows, self.dense.chunks, self.config["page_candidates"], self.config.get("complement", True))
            contexts = ["\n".join([group[0]["title"], *[r["text"] for r in group]]) for group in groups]
            values = self.dense.client.request({"op": "rerank", "question": question, "passages": contexts})["scores"]
            self._check_scores(values, len(groups))
            best = max(values)
            trace.update(gate_score=float(best), page_scores=[{"chunks": [r["chunk_id"] for r in group], "score": float(s)}
                                                            for group, s in zip(groups, values)])
            if best >= self.config["minimum_rerank_score"]:
                # Abstention is decided once per query; lower-score complementary
                # passages are retained only on pages sufficiently close to the anchor.
                for score, group in sorted(zip(values, groups), key=lambda pair: (-pair[0], pair[1][0]["chunk_id"])):
                    if score < best - self.config["support_margin"]:
                        continue
                    for row in group:
                        if scores[row["chunk_id"]] >= self.config["minimum_dense_score"]:
                            admitted.append(dict(row, relevance_score=float(score)))
                    if len(admitted) >= 5:
                        break
                admitted = admitted[:5]
        self.problem = None
        self.last_trace = trace  # Not exposed in operator prose; benchmark diagnostics only.
        return {"status": "EVIDENCE_ONLY" if admitted else "INSUFFICIENT_EVIDENCE",
                "answer": "Consultez les pages correspondantes ci-dessous." if admitted else no_recommendation,
                "citations": [], "untranslated": [],
                "retrieval": {"method": self.config["method"], "strategy": self.strategy, "experimental": True,
                              "scores_are_probabilities": False},
                "evidence": [{field: row[field] for field in ("chunk_id", "title", "source_reference", "page", "license")}
                             | {"snippet": snippet(row["text"], set(tokenize(search))), "relevance_score": row["relevance_score"]}
                             for row in admitted]}

    @staticmethod
    def _check_scores(values, length):
        if len(values) != length or not values or not all(np.isfinite(v) for v in values):
            raise ValueError("Invalid contextual relevance scores.")
