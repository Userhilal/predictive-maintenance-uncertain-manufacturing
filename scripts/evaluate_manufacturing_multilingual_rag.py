"""Compare lexical, dense and hybrid retrieval using local, approved PDFs only."""

import argparse
import json
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np

from scripts.evaluate_manufacturing_rag import evaluate, physical_pages
from src.rag import french
from src.rag.granite import DIMENSIONS, FILES, MODEL, REVISION, GraniteEncoder
from src.rag.ingest import sha256_file
from src.rag.manufacturing import DEFAULT_INDEX, NO_RECOMMENDATION, ROOT, ManufacturingDocuments, flat
from src.rag.scania import snippet


QUESTIONS = {
    "development": ROOT / "configs/manufacturing_rag_multilingual_questions.json",
    "holdout": ROOT / "configs/manufacturing_rag_multilingual_holdout.json",
}
VECTOR_CACHE = DEFAULT_INDEX.parent / "granite-experiment" / "vectors.npz"
DEVELOPMENT_THRESHOLDS = tuple(percent / 100 for percent in range(30, 91, 5))


def vectors(documents, encoder, index_sha256):
    """Use only a vector matrix built for these exact passages and model."""
    if VECTOR_CACHE.is_file():
        with np.load(VECTOR_CACHE, allow_pickle=False) as cache:
            if cache["index_sha256"].item() != index_sha256 or cache["revision"].item() != REVISION:
                raise ValueError("Le cache sémantique ne correspond pas aux passages ou à l’encodeur.")
            matrix = cache["vectors"]
    else:
        print(f"Encodage local de {len(documents.index.chunks)} passages…", flush=True)
        matrix = encoder.encode([flat(row["text"]) for row in documents.index.chunks])
        VECTOR_CACHE.parent.mkdir(parents=True, exist_ok=True)
        with VECTOR_CACHE.open("xb") as stream:
            np.savez(stream, index_sha256=index_sha256, revision=REVISION, vectors=matrix)
    if (matrix.shape != (len(documents.index.chunks), DIMENSIONS) or not np.all(np.isfinite(matrix))
            or not np.allclose(np.linalg.norm(matrix, axis=1), 1, atol=1e-5)):
        raise ValueError("Le cache sémantique contient des vecteurs invalides.")
    return matrix


def best_pages(chunks, scores, threshold):
    candidates = {}
    eligible = ((row, score) for row, score in zip(chunks, scores, strict=True) if score >= threshold)
    for row, _ in sorted(eligible, key=lambda pair: (-round(float(pair[1]), 7), pair[0]["chunk_id"])):
        candidates.setdefault((row["document_id"], row["page"]), row)
    return candidates


def compare(documents, questions, query_vectors, matrix, threshold):
    legacy = {row["question"]: documents.query(row["question"]) for row in questions}
    ranked = {}
    for item, scores in zip(questions, query_vectors @ matrix.T, strict=True):
        q = item["question"]
        ranked[q] = best_pages(documents.index.chunks, scores, threshold) if not legacy[q].get("unknown_names") else {}
    lexical = {q: dict.fromkeys((e["content_sha256"], e["page"]) for e in row["evidence"])
               for q, row in legacy.items()}

    def search(question, *, hybrid):
        candidates = ranked[question]
        order = list(candidates)
        if hybrid:
            lexical_ranks = {key: rank for rank, key in enumerate(lexical[question], 1)}
            fused = []
            for rank, key in enumerate(order, 1):
                score = 1 / (60 + rank)
                if key in lexical_ranks:
                    score += 1 / (60 + lexical_ranks[key])
                fused.append((-score, rank, key))
            order = [key for _, _, key in sorted(fused)]
        ideas = french.concepts(question, documents.vocabulary) or []
        terms = {word for idea in ideas for equivalent in idea for word in equivalent.split()}
        evidence = [documents.evidence(candidates[key], snippet(candidates[key]["text"], terms)) for key in order[:5]]
        return {"status": "EVIDENCE_ONLY" if evidence else "INSUFFICIENT_EVIDENCE", "evidence": evidence,
                "answer": "Consultez les extraits ci-dessous." if evidence else NO_RECOMMENDATION}

    return {
        "lexical": legacy.__getitem__,
        "dense": lambda question: search(question, hybrid=False),
        "hybrid": lambda question: search(question, hybrid=True),
    }


def choose_threshold(documents, questions, similarities):
    """Choose the smallest grid threshold that refuses at least 8 of 9 negatives."""
    positives = len(questions["answerable"])
    unsupported = questions["unsupported"]
    top_scores = [float(max(scores)) for row, scores in zip(unsupported, similarities[positives:], strict=True)
                  if not documents.query(row["question"]).get("unknown_names")]
    for threshold in DEVELOPMENT_THRESHOLDS:
        if sum(score >= threshold for score in top_scores) <= 1:
            return threshold
    raise ValueError("Aucun seuil de développement ne satisfait le critère de refus.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", choices=("development", "holdout"), required=True)
    parser.add_argument("--threshold", type=float, help="Frozen cosine threshold, required for the holdout.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.set == "holdout" and args.threshold is None:
        parser.error("Indiquez le seuil fixé sur le lot de développement.")
    if args.threshold is not None and not 0 < args.threshold <= 1:
        parser.error("--threshold doit être dans l’intervalle ]0, 1].")
    started = perf_counter()
    documents = ManufacturingDocuments()
    pdf_pages = physical_pages(documents, DEFAULT_INDEX.parent / "corpus")
    index_sha256 = sha256_file(DEFAULT_INDEX / "index_manifest.json")
    encoder = GraniteEncoder()
    matrix = vectors(documents, encoder, index_sha256)
    questions_path = QUESTIONS[args.set]
    questions = json.loads(questions_path.read_text(encoding="utf-8"))["sets"][args.set]
    queries = questions["answerable"] + questions["unsupported"]
    queries_encoded = encoder.encode([row["question"] for row in queries])
    threshold = args.threshold or choose_threshold(documents, questions, queries_encoded @ matrix.T)
    methods = compare(documents, queries, queries_encoded, matrix, threshold)
    result = {
        "schema": "manufacturing-rag-multilingual-evaluation-v1", "set": args.set, "use": questions["use"],
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "questions_sha256": sha256_file(questions_path), "index_manifest_sha256": index_sha256,
        "encoder": MODEL, "revision": REVISION, "weights_sha256": FILES["model.safetensors"],
        "versions": {name: version(name) for name in ("torch", "transformers", "numpy", "PyMuPDF")},
        "cosine_threshold": threshold,
        "methods": {name: evaluate(documents, questions, query=query, pdf_pages=pdf_pages) for name, query in methods.items()},
        "seconds": round(perf_counter() - started, 2),
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print("seuil cosinus", threshold)
    for name, outcome in result["methods"].items():
        print(name, json.dumps({key: outcome[key] for key in ("retrieval", "citations")}))


if __name__ == "__main__":
    main()
