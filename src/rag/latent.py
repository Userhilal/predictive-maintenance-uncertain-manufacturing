"""Optional corpus-local latent semantic ranking, with no model downloads."""
import hashlib
import json

import numpy as np

from .index import tokenize

VERSION = "tfidf-lsa-rrf-v1"


class LatentHybridIndex:
    def __init__(self, lexical, dimensions=16):
        self.lexical = lexical
        self.words = {word: i for i, word in enumerate(sorted(lexical.tfidf_idf))}
        if type(dimensions) is not int or not 2 <= dimensions <= 32 or not self.words:
            raise ValueError("Invalid latent index dimensions.")
        matrix = np.zeros((len(lexical.chunks), len(self.words)))
        for i, vector in enumerate(lexical.tfidf_vectors):
            for word, score in vector.items():
                matrix[i, self.words[word]] = score
        _, singular_values, right = np.linalg.svd(matrix, full_matrices=False)
        self.dimensions = min(dimensions, int(np.sum(singular_values > 1e-10)))
        self.projector = right[:self.dimensions].T
        dense = matrix @ self.projector
        scales = np.linalg.norm(dense, axis=1, keepdims=True)
        self.vectors = dense / np.where(scales > 0, scales, 1)
        self.fingerprint = hashlib.sha256(json.dumps({
            "version": VERSION, "dimensions": self.dimensions,
            "chunks": [(row["chunk_id"], hashlib.sha256(row["text"].encode()).hexdigest()) for row in lexical.chunks],
        }, sort_keys=True).encode()).hexdigest()

    def search(self, query, *, top_k=5):
        if type(top_k) is not int or not 1 <= top_k <= 50:
            raise ValueError("top_k must be an integer from 1 to 50")
        lexical = self.lexical.search(query, top_k=50)
        if not lexical or not self.dimensions:
            return lexical[:top_k]
        vector = np.zeros(len(self.words))
        for term in tokenize(query):
            if term in self.words:
                vector[self.words[term]] += self.lexical.tfidf_idf[term]
        projected = vector @ self.projector
        magnitude = np.linalg.norm(projected)
        if magnitude < 1e-12:
            return lexical[:top_k]
        scores = self.vectors @ (projected / magnitude)
        chunks = self.lexical.chunks
        fused = {row["chunk_id"]: [2 / (60 + rank), row] for rank, row in enumerate(lexical, 1)}
        for rank, index in enumerate(sorted(range(len(chunks)),
                                           key=lambda i: (-round(float(scores[i]), 12), chunks[i]["chunk_id"])), 1):
            if scores[index] <= 0:
                continue
            row = chunks[index]
            entry = fused.setdefault(row["chunk_id"], [0.0, row])
            entry[0] += 1 / (60 + rank)
        ranked = sorted(fused.items(), key=lambda item: (-item[1][0], item[0]))
        return [row | {"hybrid_rrf_score": score} for _, (score, row) in ranked[:top_k]]
