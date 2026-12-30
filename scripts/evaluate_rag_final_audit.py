"""Measure the document search on the independent questions of the final audit.

    .venv\\Scripts\\python.exe -m scripts.evaluate_rag_final_audit --output data/processed/app/rag-audit.json

It runs the collection that the application really serves. Each expected page must hold its quotation, or the script stops.
"""
import argparse
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from src.prediction.scania.c1_rebuild import wilson
from src.rag.ingest import load_chunks, sha256_file
from src.rag.manufacturing import DEFAULT_INDEX, ROOT, ManufacturingDocuments, flat

QUESTIONS = ROOT / "configs/manufacturing_rag_final_audit.json"
CONTROL = ROOT / "configs/manufacturing_rag_final_audit_control.json"  # Written before the correction, read after it.
ACCEPTANCE = ROOT / "configs/manufacturing_rag_final_acceptance.json"  # Written for the final acceptance. It led to the second extension.
ACCEPTANCE_CONTROL = ROOT / "configs/manufacturing_rag_final_acceptance_control.json"  # Written after that extension, read once.
SETS = {"audit": QUESTIONS, "control": CONTROL, "acceptance": ACCEPTANCE, "acceptance-control": ACCEPTANCE_CONTROL}


def check(rows, manuals):
    """Every expected page holds the words that justify it."""
    pages = defaultdict(str)
    for chunk in load_chunks(DEFAULT_INDEX)[0]:
        pages[manuals.sources_by_digest[chunk["document_id"]]["path"], chunk["page"]] += " " + flat(chunk["text"])
    squeeze = lambda text: re.sub(r"[^a-z0-9%$]", "", text.casefold())  # noqa: E731
    wrong = [row["id"] for row in rows if not any(squeeze(row["quote"]) in squeeze(pages[name, page]) for name, numbers in row["pages"].items() for page in numbers)]
    if wrong:
        raise SystemExit("Quotation not found on its page: " + ", ".join(wrong))


def measure(manuals, questions):
    check(questions["answerable"], manuals)
    details = []
    for row in questions["answerable"] + questions["unanswerable"]:
        started = perf_counter()
        answer = manuals.query(row["question"])
        found = [(item["document"], item["page"]) for item in answer["evidence"]]
        wanted = {(name, page) for name, numbers in row.get("pages", {}).items() for page in numbers}
        rank = next((i for i, item in enumerate(found, 1) if item in wanted), None)
        details.append({"id": row["id"], "kind": row["kind"], "language": row["language"], "question": row["question"], "status": answer["status"],
                        "expected": sorted(wanted), "found": found, "rank": rank, "ms": round((perf_counter() - started) * 1000, 1),
                        "right": rank is not None if wanted else not found, "untranslated": answer.get("untranslated", [])})
    return details


def summary(details):
    def share(rows):
        right = sum(row["right"] for row in rows)
        return {"right": right, "of": len(rows), "wilson_95": wilson(right, len(rows)) if rows else None}
    known, absent = [row for row in details if row["expected"]], [row for row in details if not row["expected"]]
    return {"page_in_first_five": share(known), "page_first": sum(row["rank"] == 1 for row in known), "silent": sum(not row["found"] for row in known),
            "mean_reciprocal_rank": sum(1 / row["rank"] for row in known if row["rank"]) / len(known), "refused_when_absent": share(absent),
            "by_language": {code: share([row for row in known if row["language"] == code]) for code in ("fr", "en")},
            "by_kind": {kind: share([row for row in details if row["kind"] == kind]) for kind in dict.fromkeys(row["kind"] for row in details)},
            "median_ms": sorted(row["ms"] for row in details)[len(details) // 2]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--control", action="store_true", help="Measure the control questions instead of those that led to the correction.")
    parser.add_argument("--set", choices=SETS, default="audit", help="The questions to measure.")
    args, manuals = parser.parse_args(), ManufacturingDocuments()
    output, source = args.output, SETS["control" if args.control else args.set]
    questions = json.loads(source.read_text(encoding="utf-8"))
    details = measure(manuals, questions)
    result = {"created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "questions_sha256": sha256_file(source), "questions": source.name, "retrieval": manuals.status()["retrieval"],
              "summary": summary(details), "details": details}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(result["summary"], ensure_ascii=False, indent=1))
