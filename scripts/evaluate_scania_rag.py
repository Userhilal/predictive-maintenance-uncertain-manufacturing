"""Reproduce page-level retrieval and optional local answer spot checks."""
import argparse
import json
import re

from src.rag.llm import LocalOpenAICompatibleLLM
from src.rag.scania import ScaniaDocuments

IDA = "2024_IDA_challenge_v2.pdf"
QUESTIONS = [
    ("What does in_study_repair mean in train_tte.csv?", IDA, 2, r"repair"),
    ("How is the last readout selected at random in validation?", IDA, 2, r"random"),
    ("What are the class time windows before failure?", IDA, 3, r"48.*24"),
    ("How do anonymized attributes use counters and histograms?", IDA, 2, r"histogram"),
    ("What is the real factory replacement price in Moroccan dirhams?", None, None, None),
    ("What is the truck operator's payroll and bank routing number?", None, None, None),
]


def target(row, filename, page):
    return row["source_reference"].endswith("/" + filename) and row["page"] == page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model")
    args = parser.parse_args()
    client = LocalOpenAICompatibleLLM("http://127.0.0.1:11434/v1", args.model) if args.model else None
    documents = ScaniaDocuments(llm=client)
    outcomes = []
    for question, filename, page, marker in QUESTIONS:
        result = documents.query(question)
        evidence, citations = result["evidence"], result["citations"]
        rank = next((rank for rank, row in enumerate(evidence, start=1)
                     if filename and target(row, filename, page)), None)
        if not filename:
            passed = result["status"] == "INSUFFICIENT_EVIDENCE" and not citations
        elif not client:
            passed = rank is not None
        else:
            passed = (rank is not None and result["status"] == "ANSWERED"
                      and any(target(row, filename, page) for row in citations)
                      and re.search(marker, result["answer"], flags=re.IGNORECASE | re.DOTALL) is not None)
        outcomes.append(passed)
        print(json.dumps({"question": question, "expected_page": page, "rank": rank,
                          "status": result["status"], "answer": result["answer"] if client else None,
                          "cited_pages": sorted({row["page"] for row in citations}), "passed": passed},
                         ensure_ascii=True), flush=True)
    print(f"{sum(outcomes)}/{len(outcomes)} checks passed")
    raise SystemExit(0 if all(outcomes) else 1)


if __name__ == "__main__":
    main()
