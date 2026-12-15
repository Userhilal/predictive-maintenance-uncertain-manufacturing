"""Local hybrid lexical retrieval: BM25 + sparse TF-IDF with reciprocal-rank fusion.

These sparse lexical vectors are not dense semantic embeddings. A dense
embedding backend is intentionally not enabled until an approved model and
data-use scope are selected.
"""
from __future__ import annotations

import math
import re
from collections import Counter


_TOKEN_RE = re.compile(r"\w+", flags=re.UNICODE)


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(str(text).casefold())


class HybridLexicalIndex:
    def __init__(self, chunks: list[dict], *, k1: float = 1.5, b: float = 0.75):
        if not chunks:
            raise ValueError("Cannot index an empty evidence corpus")
        self.chunks = list(chunks)
        self.k1 = float(k1)
        self.b = float(b)
        if self.k1 <= 0 or not 0 <= self.b <= 1:
            raise ValueError("Invalid BM25 parameters")
        self.tokens = [tokenize(row.get("text", "")) for row in self.chunks]
        self.lengths = [len(tokens) for tokens in self.tokens]
        self.avgdl = sum(self.lengths) / max(1, len(self.lengths))
        self.df = Counter()
        self.term_frequencies = []
        for tokens in self.tokens:
            counts = Counter(tokens)
            self.term_frequencies.append(counts)
            self.df.update(counts.keys())
        self.idf = {
            term: math.log(1.0 + (len(self.chunks) - freq + 0.5) / (freq + 0.5))
            for term, freq in self.df.items()
        }
        self.tfidf_idf = {
            term: math.log((1 + len(self.chunks)) / (1 + freq)) + 1.0
            for term, freq in self.df.items()
        }
        self.tfidf_vectors = []
        for counts in self.term_frequencies:
            vector = {term: count * self.tfidf_idf[term] for term, count in counts.items()}
            norm = math.sqrt(sum(value * value for value in vector.values()))
            self.tfidf_vectors.append(
                {term: value / norm for term, value in vector.items()} if norm else {}
            )

    def search(self, query: str, *, top_k: int = 5) -> list[dict]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must be non-empty")
        if type(top_k) is not int or not 1 <= top_k <= 50:
            raise ValueError("top_k must be an integer from 1 to 50")
        terms = tokenize(query)
        if not terms:
            return []

        bm25_scores = []
        tfidf_query = Counter(terms)
        query_vector = {
            term: count * self.tfidf_idf[term]
            for term, count in tfidf_query.items()
            if term in self.tfidf_idf
        }
        qnorm = math.sqrt(sum(value * value for value in query_vector.values()))
        if qnorm:
            query_vector = {term: value / qnorm for term, value in query_vector.items()}

        tfidf_scores = []
        for index, counts in enumerate(self.term_frequencies):
            length = self.lengths[index]
            bm25 = 0.0
            for term in terms:
                frequency = counts.get(term, 0)
                if frequency == 0:
                    continue
                denominator = frequency + self.k1 * (
                    1.0 - self.b + self.b * length / max(self.avgdl, 1e-12)
                )
                bm25 += self.idf[term] * frequency * (self.k1 + 1.0) / denominator
            bm25_scores.append(bm25)
            vector = self.tfidf_vectors[index]
            tfidf_scores.append(sum(value * vector.get(term, 0.0)
                                    for term, value in query_vector.items()))

        bm25_rank = sorted(
            range(len(self.chunks)),
            key=lambda i: (-bm25_scores[i], self.chunks[i]["chunk_id"]),
        )
        tfidf_rank = sorted(
            range(len(self.chunks)),
            key=lambda i: (-tfidf_scores[i], self.chunks[i]["chunk_id"]),
        )
        fused = {}
        for rank, index in enumerate(bm25_rank, start=1):
            if bm25_scores[index] > 0:
                fused[index] = fused.get(index, 0.0) + 1.0 / (60 + rank)
        for rank, index in enumerate(tfidf_rank, start=1):
            if tfidf_scores[index] > 0:
                fused[index] = fused.get(index, 0.0) + 1.0 / (60 + rank)

        ranked = sorted(fused, key=lambda i: (-fused[i], self.chunks[i]["chunk_id"]))
        results = []
        for index in ranked[:top_k]:
            row = dict(self.chunks[index])
            row["retrieval"] = {
                "rrf_score": float(fused[index]),
                "bm25_score": float(bm25_scores[index]),
                "tfidf_cosine": float(tfidf_scores[index]),
            }
            results.append(row)
        return results
