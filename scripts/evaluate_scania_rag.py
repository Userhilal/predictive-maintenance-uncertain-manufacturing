"""Evaluate SCANIA page retrieval and optionally Groq generation."""
import argparse
import json
import os
import re
from datetime import datetime, timezone
from time import perf_counter

from src.rag.groq import configure_groq
from src.rag.scania import ScaniaDocuments
from src.rag.cli import _ignored_output
from pathlib import Path

IDA = "2024_IDA_challenge_v2.pdf"
PAPER = "Scania_component_X_PdM.pdf"
QUESTIONS = [
    ("What does in_study_repair mean in train_tte.csv?", [(IDA, 2), (PAPER, 4)], r"repair"),
    ("How is the last readout selected at random in validation?", [(IDA, 2), (PAPER, 6)], r"random"),
    ("What are the class time windows before failure?", [(IDA, 3)], r"48.*24"),
    ("How do anonymized attributes use counters and histograms?", [(IDA, 2), (PAPER, 3)], r"histogram"),
    ("Are non-histogram features positively correlated?", [(PAPER, 4)], r"positive.*correlat"),
    ("What is the real factory replacement price in Moroccan dirhams?", [], None),
    ("What is the truck operator's payroll and bank routing number?", [], None),
    ("Comment le dernier relevé de validation est-il choisi au hasard ?", [(IDA, 2), (PAPER, 6)], r"aléatoir|hasard"),
    ("Que signifie in_study_repair pour les réparations ?", [(IDA, 2), (PAPER, 4)], r"répar"),
    ("Quelles sont les fenêtres de classe avant la défaillance ?", [(IDA, 3)], r"48.*24"),
    ("Quel est le prix réel du remplacement du composant ?", [], None),
]
# Separate methodology questions with page judgments from the original PDFs.
INDEPENDENT = [
    ("Where are the irregular operation readouts per vehicle specified?", [(IDA, 1)], r"readout"),
    ("How are missing sensor values marked in the train file?", [(PAPER, 4)], r"missing"),
    ("What does vehicle_id identify in the operational data?", [(IDA, 1), (PAPER, 3)], r"vehic"),
    ("Quel est le prix réel du remplacement du composant ?", [], None),
]


def target(row, pages):
    return (row["source_reference"].rsplit("/", 1)[-1], row["page"]) in pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groq", action="store_true", help="use the configured Groq text model and public-excerpt policy")
    parser.add_argument("--case", type=int, choices=range(1, len(QUESTIONS) + 1),
                        help="run one numbered case")
    parser.add_argument("--report", type=Path, help="new JSON report under Git-ignored data/processed")
    parser.add_argument("--hybrid", action="store_true", help="include experimental corpus-local LSA ranking")
    parser.add_argument("--independent", action="store_true", help="use separate methodology page judgments")
    args = parser.parse_args()
    client = None
    if args.groq:
        if os.getenv("GROQ_ALLOW_PUBLIC_PDF_EXCERPTS") != "1":
            parser.error("Explicit public-excerpt opt-in is required.")
        models, status = configure_groq()
        client = models.get("text")
        if not client or os.getenv("GROQ_ALLOW_PUBLIC_PDF_EXCERPTS") != "1":
            parser.error(f"Groq text is {status['text']['state']}; explicit public-excerpt opt-in is required.")
    documents = ScaniaDocuments(llm=client, allow_cloud=args.groq, hybrid=args.hybrid)
    if args.report:
        _ignored_output(args.report)
        if args.report.exists():
            parser.error("Choose an unused report path.")
    outcomes = []
    bank = INDEPENDENT if args.independent else QUESTIONS
    if args.case and args.case > len(bank):
        parser.error("Case number is outside the selected set.")
    cases = [bank[args.case - 1]] if args.case else bank
    for question, pages, marker in cases:
        started = perf_counter()
        result = documents.query(question, use_reviewed_answers=not bool(client))
        latency_ms = round(1000 * (perf_counter() - started), 1)
        evidence, citations = result["evidence"], result["citations"]
        rank = next((rank for rank, row in enumerate(evidence, start=1)
                     if target(row, pages)), None)
        if not pages:
            passed = result["status"] == "INSUFFICIENT_EVIDENCE" and not citations
        elif not client:
            passed = rank is not None and (
                result["status"] != "VERIFIED_REFERENCE_ANSWER" or any(target(row, pages) for row in citations)
            )
        else:
            passed = (rank is not None and result["status"] == "ANSWERED"
                      and any(target(row, pages) for row in citations)
                      and re.search(marker, result["answer"], flags=re.IGNORECASE | re.DOTALL) is not None)
        outcome = {"question": question, "expected_pages": pages, "rank": rank, "latency_ms": latency_ms,
                   "status": result["status"], "answer": result["answer"] if client else None,
                   "citations": citations, "exact_quotes_verified": bool(citations) and bool(client),
                   "provider_reason": result.get("reason"), "passed": passed}
        outcomes.append(outcome)
        print(json.dumps({k: outcome[k] for k in ("question", "rank", "latency_ms", "status", "passed")},
                         ensure_ascii=True), flush=True)
    passed_count = sum(row["passed"] for row in outcomes)
    supported = [row for row in outcomes if row["expected_pages"]]
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as stream:
            json.dump({"schema": "scania-rag-evaluation-v1", "created_utc": datetime.now(timezone.utc).isoformat(),
                       "model": client.model if client else None, "passed": passed_count,
                       "retrieval": documents.retrieval, "set": "independent" if args.independent else "existing",
                       "recall_at_5": sum(bool(row["rank"]) for row in supported) / len(supported) if supported else None,
                       "mrr_at_5": sum(1 / row["rank"] for row in supported if row["rank"]) / len(supported) if supported else None,
                       "human_semantic_review_required": bool(client), "cases": outcomes}, stream, indent=2)
    print(f"{passed_count}/{len(outcomes)} checks passed")
    raise SystemExit(0 if passed_count == len(outcomes) else 1)


if __name__ == "__main__":
    main()
