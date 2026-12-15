"""CLI for local, rights-gated RAG ingestion and question answering."""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .ingest import ingest_manifest, load_chunks
from .llm import client_from_environment
from .pipeline import answer_question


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
    query_parser.add_argument("--index", required=True)
    query_parser.add_argument("--question", required=True)
    query_parser.add_argument("--top-k", type=int, default=5)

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
        chunks, manifest = load_chunks(Path(args.index))
        llm = client_from_environment()
        result = answer_question(args.question, chunks, llm, top_k=args.top_k)
        result["index_schema"] = manifest["schema"]
        result["source_manifest_sha256"] = manifest["source_manifest_sha256"]
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
