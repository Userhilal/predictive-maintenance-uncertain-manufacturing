"""CLI for local, rights-gated RAG ingestion and question answering."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .groq import configure_groq
from .ingest import ingest_manifest
from .scania import DEFAULT_INDEX, ScaniaDocuments


ROOT = Path(__file__).resolve().parents[2]


def _ignored_output(path: Path):
    resolved = path.resolve()
    try:
        relative = resolved.relative_to(ROOT).as_posix()
    except ValueError as exc:
        raise SystemExit("RAG outputs must remain inside the repository's ignored data/processed folder") from exc
    if not relative.startswith("data/processed/"):
        raise SystemExit("RAG outputs must remain under data/processed/")
    subprocess.run(["git", "check-ignore", "-q", "--", relative], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(prog="pfa-rag")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest_parser = sub.add_parser("ingest")
    ingest_parser.add_argument("--manifest", required=True)
    ingest_parser.add_argument("--corpus-root", required=True)
    ingest_parser.add_argument("--output", default=None)
    ingest_parser.add_argument("--ocr-language", default="eng")

    query_parser = sub.add_parser("query")
    query_parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    query_parser.add_argument("--question", required=True)
    query_parser.add_argument("--groq", action="store_true")

    args = parser.parse_args()
    if args.command == "ingest":
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        output = Path(args.output) if args.output else ROOT / "data/processed/rag" / stamp
        _ignored_output(output)
        report = ingest_manifest(
            Path(args.manifest),
            Path(args.corpus_root),
            output,
            ocr_language=args.ocr_language,
        )
        print(json.dumps({"index_path": str(output.resolve()), **report},
                         indent=2, ensure_ascii=False))
        return

    if args.command == "query":
        llm = None
        if args.groq:
            models, status = configure_groq()
            llm = models.get("text")
            if llm is None or os.getenv("GROQ_ALLOW_PUBLIC_PDF_EXCERPTS") != "1":
                parser.error(f"Groq text is {status['text']['state']}; public-excerpt opt-in is required.")
        documents = ScaniaDocuments(index_dir=args.index, llm=llm, allow_cloud=args.groq)
        result = documents.query(args.question, use_reviewed_answers=not args.groq)
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
