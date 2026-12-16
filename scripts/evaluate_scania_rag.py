"""Reproduce page-level retrieval and optional local answer spot checks."""
import argparse
import json
import re

from src.rag.llm import LocalOpenAICompatibleLLM
from src.rag.scania import ScaniaDocuments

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
]


def target(row, pages):
    return (row["source_reference"].rsplit("/", 1)[-1], row["page"]) in pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    parser.add_argument("--case", type=int, choices=range(1, len(QUESTIONS) + 1),
                        help="run one numbered case")
    args = parser.parse_args()
    client = LocalOpenAICompatibleLLM("http://127.0.0.1:11434/v1", args.model) if args.model else None
    documents = ScaniaDocuments(llm=client)
    outcomes = []
    cases = [QUESTIONS[args.case - 1]] if args.case else QUESTIONS
    for question, pages, marker in cases:
        result = documents.query(question, use_reviewed_answers=not bool(client))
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
        outcomes.append(passed)
        print(json.dumps({"question": question, "expected_pages": pages, "rank": rank,
                          "status": result["status"], "answer": result["answer"] if client else None,
                          "cited_pages": sorted({row["page"] for row in citations}), "passed": passed},
                         ensure_ascii=True), flush=True)
    print(f"{sum(outcomes)}/{len(outcomes)} checks passed")
    raise SystemExit(0 if all(outcomes) else 1)


if __name__ == "__main__":
    main()
