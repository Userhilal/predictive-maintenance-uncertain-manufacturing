"""Evaluate an offline multilingual reranker over the approved maintenance manuals."""

import argparse
import gc
import hashlib
import json
import math
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from scripts.evaluate_manufacturing_multilingual_rag import best_pages, compare, vectors
from scripts.evaluate_manufacturing_rag import evaluate, physical_pages
from src.rag import french, granite, reranker
from src.rag.ingest import sha256_file
from src.rag.manufacturing import DEFAULT_INDEX, NO_RECOMMENDATION, ROOT, ManufacturingDocuments, flat
from src.rag.scania import snippet


OLD_COSINE_THRESHOLD = 0.75  # Frozen by the previous experiment, remeasured on the new questions.
DENSE_PAGES = 12
LEXICAL_EXTRA_PAGES = 4
DEVELOPMENT_REPORT = ROOT / "docs/modeling/manufacturing_rag_rerank_development.json"


def page_key(row):
    return row["document_id"], row["page"]


def pool(documents, scores, terms):
    dense = best_pages(documents.index.chunks, scores, -1)
    candidates = dict(list(dense.items())[:DENSE_PAGES])
    if terms:
        limit = len(candidates) + LEXICAL_EXTRA_PAGES
        for row in documents.index.search(" ".join(sorted(terms)), top_k=20):
            candidates.setdefault(page_key(row), row)
            if len(candidates) >= limit:
                break
    return list(candidates.values())


def threshold_from_development(rows):
    """Freeze the next tenth above the strongest unsupported passage on development."""
    observed = [score for row in rows for _, score in row]
    if not observed or not all(math.isfinite(score) for score in observed):
        raise ValueError("Un score hors corpus fini est nécessaire au réglage du seuil.")
    return (math.floor(10 * max(observed)) + 1) / 10


def reranked_answer(documents, ranked, terms, threshold):
    eligible = [row for row, score in ranked if score >= threshold][:5]
    return {"status": "EVIDENCE_ONLY" if eligible else "INSUFFICIENT_EVIDENCE",
            "answer": "Consultez les extraits ci-dessous." if eligible else NO_RECOMMENDATION,
            "evidence": [documents.evidence(row, snippet(row["text"], terms)) for row in eligible]}


def rank_all(documents, queries, similarities, baseline, *, progress=True):
    classifier = reranker.CrossEncoder()
    results, query_terms = {}, {}
    for item, scores in zip(queries, similarities, strict=True):
        question = item["question"]
        ideas = french.concepts(question, documents.vocabulary) or []
        terms = {word for idea in ideas for alternative in idea for word in alternative.split()}
        query_terms[question] = terms
        rows = [] if baseline(question).get("unknown_names") else pool(documents, scores, terms)
        relevance = classifier.score(question, [flat(row["text"]) for row in rows])
        if not all(map(math.isfinite, relevance)):
            raise ValueError("Le modèle a fourni un score de pertinence non fini.")
        results[question] = sorted(zip(rows, relevance, strict=True),
                                   key=lambda pair: (-pair[1], pair[0]["chunk_id"]))
        if progress:
            print(item["id"], len(rows), flush=True)
    return results, query_terms


def encode_queries(documents, queries, index_sha256):
    encoder = granite.GraniteEncoder()
    matrix = vectors(documents, encoder, index_sha256)
    query_vectors = encoder.encode([row["question"] for row in queries])
    del encoder
    gc.collect()
    return query_vectors, matrix


def query_locally(question):
    """Run the tested candidate independently from the normal application."""
    if not 1 <= len(question.strip()) <= 600:
        raise ValueError("Saisissez une question de 1 à 600 caractères.")
    development = json.loads(DEVELOPMENT_REPORT.read_text(encoding="utf-8"))
    threshold = development["ranker_logit_threshold"]
    if (development["encoder_revision"] != granite.REVISION
            or development["reranker_revision"] != reranker.REVISION or not math.isfinite(threshold)):
        raise ValueError("Le rapport de développement ne correspond pas aux modèles de classement.")
    documents = ManufacturingDocuments()
    pages = physical_pages(documents, DEFAULT_INDEX.parent / "corpus")
    queries = [{"question": question}]
    index_sha256 = sha256_file(DEFAULT_INDEX / "index_manifest.json")
    query_vectors, matrix = encode_queries(documents, queries, index_sha256)
    ranked, terms = rank_all(documents, queries, query_vectors @ matrix.T, documents.query, progress=False)
    result = reranked_answer(documents, ranked[question], terms[question], threshold)
    for row in result["evidence"]:
        if row["snippet"].strip("…") not in pages[(row["title"], row["page"])]:
            raise ValueError("Un extrait ne figure pas sur la page originale du PDF.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--set", choices=("development", "holdout"))
    mode.add_argument("--question", help="Essayer directement le candidat local sur les manuels validés.")
    parser.add_argument("--threshold", type=float, help="Score logit figé à partir du lot de développement.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.question is not None:
        if args.threshold is not None or args.output is not None:
            parser.error("--question utilise le seuil de développement et affiche sa réponse.")
        print(json.dumps(query_locally(args.question), ensure_ascii=False))
        return
    if args.output is None:
        parser.error("--set nécessite le chemin d’un nouveau rapport avec --output.")
    if args.set == "holdout" and (args.threshold is None or not math.isfinite(args.threshold)):
        parser.error("Indiquez le seuil fini fixé sur le lot de développement.")
    if args.set == "development" and args.threshold is not None:
        parser.error("Le seuil de développement est calculé par la règle fixée.")
    if args.output.exists():
        parser.error("Choisissez un chemin de rapport libre.")

    started = perf_counter()
    questions_path = ROOT / f"configs/manufacturing_rag_rerank_{args.set}.json"
    questions_text = questions_path.read_text(encoding="utf-8")
    questions = json.loads(questions_text)
    queries = questions["answerable"] + questions["unsupported"]
    documents = ManufacturingDocuments()
    pdf_pages = physical_pages(documents, DEFAULT_INDEX.parent / "corpus")
    index_sha256 = sha256_file(DEFAULT_INDEX / "index_manifest.json")
    query_vectors, matrix = encode_queries(documents, queries, index_sha256)
    methods = compare(documents, queries, query_vectors, matrix, OLD_COSINE_THRESHOLD)
    ranked, terms = rank_all(documents, queries, query_vectors @ matrix.T, methods["lexical"])
    threshold = args.threshold
    if threshold is None:
        threshold = threshold_from_development([ranked[row["question"]] for row in questions["unsupported"]])

    def search(question):
        return reranked_answer(documents, ranked[question], terms[question], threshold)

    methods = {"lexical": methods["lexical"], "previous_hybrid": methods["hybrid"], "reranked": search}
    outcomes = {name: evaluate(documents, questions, query=query, pdf_pages=pdf_pages) for name, query in methods.items()}
    score_report = []
    for item in queries:
        rows = ranked[item["question"]]
        pages = [{"document": documents.sources_by_digest[row["document_id"]]["path"], "page": row["page"],
                  "score": round(score, 5)} for row, score in rows[:5]]
        expected = {(name, page) for name, values in item.get("pages", {}).items() for page in values}
        candidate_hit = any((documents.sources_by_digest[row["document_id"]]["path"], row["page"]) in expected for row, _ in rows)
        score_report.append({"id": item["id"], "candidate_pool_contains_expected_page": candidate_hit, "top_candidates": pages})
    result = {
        "schema": "manufacturing-rag-reranker-evaluation-v1", "set": args.set, "use": questions["use"],
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "questions_sha256": hashlib.sha256(questions_text.encode()).hexdigest(), "index_manifest_sha256": index_sha256,
        "dense_encoder": granite.MODEL, "encoder_revision": granite.REVISION,
        "encoder_weights_sha256": granite.FILES["model.safetensors"],
        "reranker": reranker.MODEL, "reranker_revision": reranker.REVISION,
        "reranker_weights_sha256": reranker.FILES["model.safetensors"],
        "versions": {name: version(name) for name in ("torch", "transformers", "numpy", "PyMuPDF")},
        "cosine_threshold_previous_hybrid": OLD_COSINE_THRESHOLD, "ranker_logit_threshold": threshold,
        "results": outcomes, "reranking": score_report, "seconds": round(perf_counter() - started, 2),
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print("seuil du reclassement", threshold)
    for name, outcome in outcomes.items():
        print(name, json.dumps({key: outcome[key] for key in ("retrieval", "citations")}))


if __name__ == "__main__":
    main()
