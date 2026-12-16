"""Reproduce page-level retrieval and optional local answer spot checks."""
import argparse
import json
import re

from src.rag.groq import configure_groq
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
    ("Comment le dernier relevé de validation est-il choisi au hasard ?", [(IDA, 2), (PAPER, 6)], r"aléatoir|hasard"),
    ("Que signifie in_study_repair pour les réparations ?", [(IDA, 2), (PAPER, 4)], r"répar"),
    ("Quelles sont les fenêtres de classe avant la défaillance ?", [(IDA, 3)], r"48.*24"),
    ("Quel est le prix réel du remplacement du composant ?", [], None),
]


def target(row, pages):
    return (row["source_reference"].rsplit("/", 1)[-1], row["page"]) in pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groq", action="store_true", help="use the configured Groq text model and public-excerpt policy")
    parser.add_argument("--case", type=int, choices=range(1, len(QUESTIONS) + 1),
                        help="run one numbered case")
    args = parser.parse_args()
    client = None
    if args.groq:
        import os
        models, status = configure_groq()
        client = models.get("text")
        if not client or os.getenv("GROQ_ALLOW_PUBLIC_PDF_EXCERPTS") != "1":
            parser.error(f"Groq text is {status['text']['state']}; explicit public-excerpt opt-in is required.")
    documents = ScaniaDocuments(llm=client, allow_cloud=args.groq)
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
