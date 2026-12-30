"""Measure manufacturing document retrieval and, separately, quotation correctness.

The questions and their expected pages are fixed in configs/manufacturing_rag_questions.json, and in
configs/manufacturing_rag_questions_fr.json for full French sentences (--french).
Recall@5 divides relevant pages retrieved in the first five passages by all judged relevant pages.
Every excerpt and guidance quotation is compared with the text extracted from the cited page.

    python -m scripts.evaluate_manufacturing_rag --questions QUESTIONS.json --output NEW_REPORT.json [--index INDEX]
"""
import argparse
import json
import unicodedata
from datetime import datetime, timezone
from math import log2
from pathlib import Path

from src.rag.ingest import load_chunks, sha256_file
from src.rag.manufacturing import DEFAULT_INDEX, ManufacturingDocuments, flat

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "configs/manufacturing_rag_questions.json"
OUTPUT = ROOT / "docs/modeling/manufacturing_rag_evaluation.json"
FRENCH = ROOT / "configs/manufacturing_rag_questions_fr.json", ROOT / "docs/modeling/manufacturing_rag_evaluation_fr.json"


def physical_pages(documents, corpus):
    """Read the original approved PDFs and bind passages to physical pages."""
    import pymupdf

    pages = {}
    for source in documents.sources:
        path = corpus / source["path"]
        if sha256_file(path) != source["content_sha256"]:
            raise ValueError(f"PDF source SHA-256 mismatch: {path.name}")
        with pymupdf.open(path) as pdf:
            if len(pdf) != source["page_count"]:
                raise ValueError(f"PDF source page count mismatch: {path.name}")
            for number, page in enumerate(pdf, 1):
                pages[(source["title"], number)] = flat(unicodedata.normalize("NFC", page.get_text()).replace("\u00ad", ""))
    return pages


def evaluate(documents, questions, index_dir=DEFAULT_INDEX, *, query=None, pdf_pages=None):
    if not questions.get("answerable"):
        raise ValueError("An evaluation set needs at least one answerable question.")
    if any(not item.get("pages") or not any(item["pages"].values()) for item in questions["answerable"]):
        raise ValueError("Every answerable question needs judged relevant pages.")
    paths = {row["title"]: row["path"] for row in documents.sources}
    chunks, _ = load_chunks(index_dir)
    text = {row["chunk_id"]: flat(row["text"]) for row in chunks}
    place = {row["chunk_id"]: (row["title"], row["page"]) for row in chunks}
    query = documents.query if query is None else query
    answered, excerpts, faithful, faithful_pdf = [], 0, 0, 0
    for item in questions["answerable"] + questions["unsupported"]:
        answer = query(item["question"])
        found = answer["evidence"][:5]
        for row in found:
            excerpts += 1
            citation = (row["title"], row["page"])
            quotation = row["snippet"].strip("…")
            faithful += bool(quotation and row["chunk_id"] in text and quotation in text[row["chunk_id"]]
                             and place[row["chunk_id"]] == citation)
            if pdf_pages is not None:
                faithful_pdf += bool(quotation and quotation in pdf_pages.get(citation, ""))
        pages = [(paths.get(row["title"], row["title"]), row["page"]) for row in found]
        expected = {(name, page) for name, rows in item.get("pages", {}).items() for page in rows}
        rank = next((i for i, page in enumerate(pages, 1) if page in expected), None)
        ordered = list(dict.fromkeys(pages))  # Two passages of one page count once.
        gain = sum(1 / log2(i + 1) for i, page in enumerate(ordered, 1) if page in expected)
        best = sum(1 / log2(i + 1) for i in range(1, min(5, len(expected)) + 1))
        answered.append({"id": item["id"], "status": answer.get("status"), "returned": [f"{name} p.{page}" for name, page in pages],
                         "first_expected_rank": rank, **({"recall_at_5": round(len(expected & set(pages)) / len(expected), 4),
                                                          "capped_recall_at_5": round(len(expected & set(pages)) / min(5, len(expected)), 4),
                                                          "ndcg_at_5": round(gain / best, 4)} if expected else {})})
    n = len(questions["answerable"])
    known, unknown = answered[:n], answered[n:]
    ranks = [row["first_expected_rank"] for row in known]
    guidance = [entry for rows in documents.guidance.values() for entry in rows]
    refusals = sum(row["status"] in (None, "INSUFFICIENT_EVIDENCE") and not row["returned"] for row in unknown)
    pdf_checks = {} if pdf_pages is None else {
        "excerpts_found_in_original_pdf": faithful_pdf,
        "guidance_found_in_original_pdf": sum(row["quote"] in pdf_pages[(row["title"], row["page"])] for row in guidance),
    }
    return {
        "retrieval": {
            "answerable_questions": n,
            "hit_at_1": sum(r == 1 for r in ranks) / n, "hit_at_3": sum(bool(r and r <= 3) for r in ranks) / n,
            "hit_at_5": sum(bool(r) for r in ranks) / n,
            "mean_reciprocal_rank_at_5": round(sum(1 / r for r in ranks if r) / n, 4),
            "page_recall_at_5": round(sum(row["recall_at_5"] for row in known) / n, 4),
            "capped_page_recall_at_5": round(sum(row["capped_recall_at_5"] for row in known) / n, 4),
            "ndcg_at_5": round(sum(row["ndcg_at_5"] for row in known) / n, 4),
            "no_passage_returned": [row["id"] for row in known if not row["returned"]],
            "unsupported_questions": len(unknown),
            "unsupported_correctly_refused": refusals,
            "correct_refusal_rate": refusals / len(unknown) if unknown else None,
            "unsupported_with_passages": [row["id"] for row in unknown if row["returned"]]},
        "citations": {"excerpts_checked": excerpts, "excerpts_found_on_cited_page": faithful,
                      "guidance_quotations": len(guidance), "guidance_quotations_found_on_cited_page": len(guidance),
                      "guidance_check": "Loading fails if one quotation is missing from its page", **pdf_checks},
        "questions": answered,
    }


def shown(path):
    """The path inside the project. The report is public, so a folder elsewhere keeps only its name."""
    path = Path(path).resolve()
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.name


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--french", action="store_true")
    parser.add_argument("--questions", type=Path, help="Independent, predeclared page judgments")
    parser.add_argument("--output", type=Path, help="New report path; default is a timestamped v2 report, never the historical file")
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--verify-pdfs", action="store_true", help="Check quotations against the original PDFs. Needs PyMuPDF.")
    args = parser.parse_args(argv)
    questions = args.questions or (FRENCH[0] if args.french else QUESTIONS)
    if args.output is None:
        historical = FRENCH[1] if args.french else OUTPUT
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        args.output = historical.with_name(f"{historical.stem}-v2-{stamp}.json")
    if args.output.exists():
        parser.error("The output already exists. Choose a new path to preserve prior evidence.")
    documents = ManufacturingDocuments(args.index)
    pdf_pages = physical_pages(documents, DEFAULT_INDEX.parent / "corpus") if args.verify_pdfs else None
    sets = json.loads(questions.read_text(encoding="utf-8"))["sets"]
    result = {
        "schema": "manufacturing-rag-evaluation-v2",
        "questions_sha256": sha256_file(questions), "method": "BM25 and TF-IDF with reciprocal rank fusion",
        "index_path": shown(args.index), "index_chunks_sha256": sha256_file(args.index / "chunks.jsonl"),
        "metric_definition": "First five passages; recall denominator is ALL judged relevant pages, not min(5, relevant pages), which is reported apart as capped recall. Reports of schema v1 used the capped definition. Duplicate pages count once for recall and nDCG; reciprocal rank uses passage rank.",
        "language_model": None, "relevance": "Binary, by page. A page is relevant when it was listed before the measure.",
        "limits": "Small set written by the developer. Expected pages were chosen by reading, not by an expert panel.",
        "sets": {name: {"use": rows["use"], **evaluate(documents, rows, args.index, pdf_pages=pdf_pages)} for name, rows in sets.items()}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    for name, block in result["sets"].items():
        print(name, json.dumps({k: block[k] for k in ("retrieval", "citations")}, indent=1))
        for row in block["questions"]:
            print(row["id"], row["first_expected_rank"], row["returned"])


if __name__ == "__main__":
    main()
