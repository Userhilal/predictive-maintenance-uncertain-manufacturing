"""Measure manufacturing document retrieval and, separately, quotation correctness.

The questions and their expected pages are fixed in configs/manufacturing_rag_questions.json, and in
configs/manufacturing_rag_questions_fr.json for full French sentences (--french).
Page recall is limited to five pages, because a search returns five passages at most.
Every excerpt and guidance quotation is compared with the text extracted from the cited page.

    python -m scripts.evaluate_manufacturing_rag [--french]
"""
import argparse
import json
from math import log2
from pathlib import Path

from src.rag.ingest import load_chunks, sha256_file
from src.rag.manufacturing import DEFAULT_INDEX, ManufacturingDocuments, flat

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "configs/manufacturing_rag_questions.json"
OUTPUT = ROOT / "docs/modeling/manufacturing_rag_evaluation.json"
FRENCH = ROOT / "configs/manufacturing_rag_questions_fr.json", ROOT / "docs/modeling/manufacturing_rag_evaluation_fr.json"


def evaluate(documents, questions):
    paths = {row["title"]: row["path"] for row in documents.sources}
    chunks, _ = load_chunks(DEFAULT_INDEX)
    text = {row["chunk_id"]: flat(row["text"]) for row in chunks}
    place = {row["chunk_id"]: (row["title"], row["page"]) for row in chunks}
    answered, excerpts, faithful = [], 0, 0
    for item in questions["answerable"] + questions["unsupported"]:
        found = documents.query(item["question"])["evidence"]
        for row in found:
            excerpts += 1
            faithful += (row["snippet"].strip("…") in text[row["chunk_id"]]
                         and place[row["chunk_id"]] == (row["title"], row["page"]))
        pages = [(paths[row["title"]], row["page"]) for row in found]
        expected = {(name, page) for name, rows in item.get("pages", {}).items() for page in rows}
        rank = next((i for i, page in enumerate(pages, 1) if page in expected), None)
        ordered = list(dict.fromkeys(pages))  # Two passages of one page count once.
        gain = sum(1 / log2(i + 1) for i, page in enumerate(ordered, 1) if page in expected)
        best = sum(1 / log2(i + 1) for i in range(1, min(5, len(expected)) + 1))
        answered.append({"id": item["id"], "returned": [f"{name} p.{page}" for name, page in pages],
                         "first_expected_rank": rank, **({"recall_at_5": round(len(expected & set(pages)) / min(5, len(expected)), 4),
                                                          "ndcg_at_5": round(gain / best, 4)} if expected else {})})
    n = len(questions["answerable"])
    known, unknown = answered[:n], answered[n:]
    ranks = [row["first_expected_rank"] for row in known]
    guidance = [entry for rows in documents.guidance.values() for entry in rows]
    return {
        "retrieval": {
            "answerable_questions": n,
            "hit_at_1": sum(r == 1 for r in ranks) / n, "hit_at_3": sum(bool(r and r <= 3) for r in ranks) / n,
            "hit_at_5": sum(bool(r) for r in ranks) / n,
            "mean_reciprocal_rank_at_5": round(sum(1 / r for r in ranks if r) / n, 4),
            "page_recall_at_5": round(sum(row["recall_at_5"] for row in known) / n, 4),
            "ndcg_at_5": round(sum(row["ndcg_at_5"] for row in known) / n, 4),
            "no_passage_returned": [row["id"] for row in known if not row["returned"]],
            "unsupported_questions": len(unknown),
            "unsupported_correctly_refused": sum(not row["returned"] for row in unknown),
            "unsupported_with_passages": [row["id"] for row in unknown if row["returned"]]},
        "citations": {"excerpts_checked": excerpts, "excerpts_found_on_cited_page": faithful,
                      "guidance_quotations": len(guidance), "guidance_quotations_found_on_cited_page": len(guidance),
                      "guidance_check": "Loading fails if one quotation is missing from its page"},
        "questions": answered,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--french", action="store_true")
    if parser.parse_args().french:
        QUESTIONS, OUTPUT = FRENCH
    documents = ManufacturingDocuments()
    sets = json.loads(QUESTIONS.read_text(encoding="utf-8"))["sets"]
    result = {
        "schema": "manufacturing-rag-evaluation-v1",
        "questions_sha256": sha256_file(QUESTIONS), "method": "BM25 and TF-IDF with reciprocal rank fusion",
        "language_model": None, "relevance": "Binary, by page. A page is relevant when it was listed before the measure.",
        "limits": "Small set written by the developer. Expected pages were chosen by reading, not by an expert panel.",
        "sets": {name: {"use": rows["use"], **evaluate(documents, rows)} for name, rows in sets.items()}}
    OUTPUT.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    for name, block in result["sets"].items():
        print(name, json.dumps({k: block[k] for k in ("retrieval", "citations")}, indent=1))
        for row in block["questions"]:
            print(row["id"], row["first_expected_rank"], row["returned"])
