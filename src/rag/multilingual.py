"""Optional versioned E5 retrieval. The lexical production default is preserved."""
import atexit
import json
import os
from collections import Counter
from pathlib import Path
import queue
import subprocess
from threading import Lock, Thread

import numpy as np

from .ingest import sha256_file

ROOT = Path(__file__).resolve().parents[2]
MODEL_ID = "intfloat/multilingual-e5-small"
MODEL_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
RERANK_ID = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
RERANK_REVISION = "1427fd652930e4ba29e8149678df786c240d8825"
MODEL_FILES = ("config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "sentencepiece.bpe.model")


def model_path(model, revision):
    hub = Path(os.environ.get("HF_HUB_CACHE", Path.home() / ".cache/huggingface/hub"))
    return hub / ("models--" + model.replace("/", "--")) / "snapshots" / revision


def model_fingerprints(model, revision):
    path = model_path(model, revision)
    return {name: sha256_file(path / name) for name in MODEL_FILES}


class EncoderClient:
    """One locked worker shared by the dashboard/agent; bounded IPC, no network."""
    def __init__(self, timeout=120, worker_module="src.rag.embedding_worker", worker_args=()):
        interpreter = ROOT / "vision_env/.venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not interpreter.is_file():
            raise ValueError("L'environnement d'encodage existant est indisponible.")
        self.lock, self.inbox, self.timeout = Lock(), queue.Queue(), timeout
        command = [str(interpreter), "-m", worker_module, "--model-dir", str(model_path(MODEL_ID, MODEL_REVISION)),
                   "--rerank-dir", str(model_path(RERANK_ID, RERANK_REVISION)), *worker_args]
        self.process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, encoding="utf-8", bufsize=1)
        def read():
            for line in self.process.stdout:
                self.inbox.put(line)
            self.inbox.put(None)
        Thread(target=read, daemon=True).start()
        atexit.register(self.close)
        self.runtime = self._read()
        if self.runtime.get("ready") is not True:
            self.close()
            raise ValueError("Encodeur non disponible.")

    def _read(self):
        try:
            line = self.inbox.get(timeout=self.timeout)
        except queue.Empty:
            self.close()
            raise TimeoutError("L'encodeur documentaire n'a pas répondu dans le délai prévu.") from None
        if line is None:
            raise ValueError("L'encodeur documentaire s'est arrêté.")
        value = json.loads(line)
        if not isinstance(value, dict) or "error" in value:
            raise ValueError("L'encodeur documentaire n'a pas pu traiter la recherche.")
        self.last_memory = {key: value[key] for key in ("worker_rss_bytes", "worker_peak_rss_bytes") if key in value}
        return value

    def request(self, payload):
        with self.lock:
            if self.process.poll() is not None:
                raise ValueError("L'encodeur documentaire s'est arrêté.")
            self.process.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self.process.stdin.flush()
            return self._read()

    def close(self):
        process = getattr(self, "process", None)
        if process is not None and process.poll() is None:
            try:
                process.stdin.close()
                process.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                process.terminate()


class DenseIndex:
    def __init__(self, folder, chunks, chunks_sha256, client, worker_file=None):
        folder = Path(folder)
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        if manifest.get("schema") != "manufacturing-e5-index-v1" or manifest["chunks_sha256"] != chunks_sha256:
            raise ValueError("L'index multilingue ne correspond pas aux passages approuvés.")
        if manifest.get("worker_sha256") != sha256_file(worker_file or ROOT / "src/rag/embedding_worker.py"):
            raise ValueError("Le code d'encodage ne correspond pas à la version de l'index.")
        if manifest["chunk_ids"] != [c["chunk_id"] for c in chunks]:
            raise ValueError("L'ordre des passages de l'index multilingue a changé.")
        if manifest["model_id"] != MODEL_ID or manifest["model_revision"] != MODEL_REVISION:
            raise ValueError("La révision de l'encodeur n'est pas approuvée.")
        if manifest["model_sha256"] != model_fingerprints(MODEL_ID, MODEL_REVISION):
            raise ValueError("L'empreinte de l'encodeur a changé.")
        for name in ("vectors.npy", "owners.npy"):
            if sha256_file(folder / name) != manifest["files_sha256"][name]:
                raise ValueError("L'empreinte des vecteurs multilingues a changé.")
        self.vectors = np.load(folder / "vectors.npy", allow_pickle=False)
        self.owners = np.load(folder / "owners.npy", allow_pickle=False)
        if (self.vectors.ndim != 2 or self.vectors.shape[1] != 384 or len(self.owners) != len(self.vectors)
                or not np.isfinite(self.vectors).all() or not np.allclose(np.linalg.norm(self.vectors, axis=1), 1, atol=1e-4)
                or self.owners.dtype.kind not in "iu" or set(self.owners.tolist()) != set(range(len(chunks)))):
            raise ValueError("Les dimensions ou valeurs de l'index multilingue sont invalides.")
        self.chunks, self.client, self.manifest = chunks, client, manifest

    def search(self, question, top_k=20):
        encoded = self.client.request({"op": "encode", "kind": "query", "texts": [question]})
        query = np.asarray(encoded["vectors"], dtype=np.float32)
        if query.shape != (1, 384) or not np.isfinite(query).all():
            raise ValueError("Vecteur de recherche invalide.")
        scores = np.full(len(self.chunks), -np.inf)
        np.maximum.at(scores, self.owners, (self.vectors @ query[0]))
        ranked = sorted(range(len(scores)), key=lambda i: (-float(scores[i]), self.chunks[i]["chunk_id"]))[:top_k]
        return [dict(self.chunks[i], dense_score=float(scores[i])) for i in ranked]


def fuse(lexical, dense, limit=20, constant=60):
    """Each independent ranking contributes once. Deterministic ties by chunk id."""
    scores, rows = {}, {}
    for ranking in (lexical, dense):
        seen = set()
        for rank, row in enumerate(ranking, 1):
            key = row["chunk_id"]
            if key in seen:
                continue
            seen.add(key)
            scores[key] = scores.get(key, 0) + 1 / (constant + rank)
            rows[key] = dict(rows.get(key, {}), **row)
    return [dict(rows[key], fusion_score=scores[key]) for key in sorted(scores, key=lambda key: (-scores[key], key))[:limit]]


def bm25(index, query, limit=20):
    from .index import tokenize
    scores = []
    for i, counts in enumerate(index.term_frequencies):
        score = 0.0
        for term, count in Counter(tokenize(query)).items():
            frequency = counts.get(term, 0)
            if frequency:
                denominator = frequency + index.k1 * (1 - index.b + index.b * index.lengths[i] / index.avgdl)
                score += count * index.idf[term] * frequency * (index.k1 + 1) / denominator
        if score > 0:
            scores.append((score, index.chunks[i]))
    return [dict(row, bm25_score=score) for score, row in sorted(scores, key=lambda x: (-x[0], x[1]["chunk_id"]))[:limit]]


class MultilingualDocuments:
    """Keep all corpus/quotation checks in the existing service; optional FR ranking."""
    def __init__(self, baseline, dense, config):
        self.baseline, self.dense, self.config = baseline, dense, dict(config)
        self.sources, self.guidance = baseline.sources, baseline.guidance
        self.problem = None
        if (type(config["candidates"]) is not int or not 5 <= config["candidates"] <= 50
                or type(config["rrf_constant"]) is not int or config["rrf_constant"] <= 0
                or type(config["preserve_english"]) is not bool
                or not np.isfinite(config["minimum_dense_score"]) or not -1 <= config["minimum_dense_score"] <= 1
                or not np.isfinite(config["minimum_rerank_score"])):
            raise ValueError("Invalid multilingual retrieval configuration.")
        if config["method"] not in ("dense", "hybrid", "hybrid_rerank"):
            raise ValueError("Unknown multilingual retrieval method.")
        if config["method"] == "hybrid_rerank" and config["reranker_sha256"] != model_fingerprints(RERANK_ID, RERANK_REVISION):
            raise ValueError("L'empreinte du reranker a changé.")

    def status(self):
        value = self.baseline.status()
        value["retrieval"] = {"method": self.config["method"], "experimental": True,
                              "english_policy": "lexical" if self.config["preserve_english"] else "candidate",
                              "model": MODEL_ID, "revision": MODEL_REVISION, "index_version": self.config["index"],
                              "degraded": bool(self.problem), "score_semantics": "Uncalibrated relevance scores, not probabilities"}
        return value

    def recommend(self, modes):
        return self.baseline.recommend(modes)

    def query(self, question):
        from . import french
        from .manufacturing import NO_RECOMMENDATION
        from .scania import snippet
        original = self.baseline.query(question)  # Keeps input validation and unknown-code refusal.
        ideas = french.concepts(question, self.baseline.vocabulary)
        if original.get("unknown_names") or (self.config["preserve_english"] and ideas is None):
            return dict(original, retrieval={"method": "lexical", "reason": "existing_language_or_name_guard"})
        try:
            return self._query(question, ideas, snippet, NO_RECOMMENDATION)
        except (OSError, ValueError, TimeoutError, KeyError, TypeError, queue.Empty):
            self.problem = "Le moteur multilingue est indisponible. La recherche lexicale a pris le relais."
            return dict(original, retrieval={"method": "lexical", "degraded": True}, retrieval_warning=self.problem)

    def _query(self, question, ideas, snippet, no_recommendation):
        from .index import tokenize
        # Score every chunk once. A BM25-only candidate must retain its real
        # cosine; absence from the dense shortlist is NOT a negative score.
        all_dense = self.dense.search(question, top_k=len(getattr(self.dense, "chunks", [])) or self.config["candidates"])
        dense = all_dense[:self.config["candidates"]]
        method = self.config["method"]
        search = " ".join(english for idea in ideas for english in idea) if ideas is not None else question
        rows = dense if method == "dense" else fuse(bm25(self.baseline.index, search, self.config["candidates"]), dense,
                                                    self.config["candidates"], self.config["rrf_constant"])
        if method == "hybrid_rerank":
            result = self.dense.client.request({"op": "rerank", "question": question, "passages": [row["text"] for row in rows]})
            scores = result["scores"]
            if len(scores) != len(rows) or not all(np.isfinite(s) for s in scores):
                raise ValueError("Invalid reranker output.")
            rows = [dict(row, rerank_score=float(score)) for row, score in zip(rows, scores)]
            rows.sort(key=lambda row: (-row["rerank_score"], row["chunk_id"]))
        # A dense candidate's high cosine is not evidence of calibrated relevance.
        # Gates are declared in the configuration and measured only on development.
        dense_scores = {row["chunk_id"]: row["dense_score"] for row in all_dense}
        matches = [row for row in rows if dense_scores.get(row["chunk_id"], -1) >= self.config["minimum_dense_score"]
                   and (method != "hybrid_rerank" or row["rerank_score"] >= self.config["minimum_rerank_score"])][:5]
        self.problem = None
        return {"status": "EVIDENCE_ONLY" if matches else "INSUFFICIENT_EVIDENCE",
                "answer": "Consultez les pages correspondantes ci-dessous." if matches else no_recommendation,
                "citations": [], "untranslated": [],
                "retrieval": {"method": method, "experimental": True, "scores_are_probabilities": False},
                "evidence": [{field: row[field] for field in ("chunk_id", "title", "source_reference", "page", "license")}
                             | {"snippet": snippet(row["text"], set(tokenize(search))),
                                "relevance_score": row.get("rerank_score", dense_scores[row["chunk_id"]])} for row in matches]}


class LexicalFallback:
    def __init__(self, baseline):
        self.baseline = baseline
        self.sources, self.guidance = baseline.sources, baseline.guidance
    def recommend(self, modes):
        return self.baseline.recommend(modes)
    def status(self):
        value = self.baseline.status()
        value["retrieval"]["degraded"] = True
        value["retrieval"]["warning"] = "Index multilingue indisponible ; moteur lexical actif."
        return value
    def query(self, question):
        return dict(self.baseline.query(question), retrieval={"method": "lexical", "degraded": True},
                    retrieval_warning="Recherche multilingue indisponible ; recherche lexicale utilisée.")
