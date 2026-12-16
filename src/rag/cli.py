"""CLI for local, rights-gated RAG ingestion and question answering."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .groq import configure_groq
from .ingest import ingest_manifest, load_chunks, sha256_file
from .index import HybridLexicalIndex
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


def approved_library_search(index, manifest, trusted_hash, question):
    if not re.fullmatch("[a-fA-F0-9]{64}", trusted_hash) or sha256_file(manifest) != trusted_hash.lower():
        raise ValueError("The owner-approved source manifest fingerprint does not match.")
    approved = json.loads(manifest.read_text(encoding="utf-8")).get("documents", [])
    by_hash = {item["content_sha256"]: item for item in approved if item.get("rights_status") == "APPROVED"
               and re.fullmatch("[a-f0-9]{64}", item.get("content_sha256", ""))}
    if not by_hash or len(by_hash) != len(approved):
        raise ValueError("Every additional document requires explicit approval and a unique original SHA-256.")
    chunks, metadata = load_chunks(index)
    if metadata.get("source_manifest_sha256") != trusted_hash.lower():
        raise ValueError("This index was not built from the approved manifest.")
    for row in chunks:
        source = by_hash.get(row.get("document_id"))
        if source is None or any(row.get(key) != source.get(key) for key in (
            "title", "source_reference", "document_version", "license", "rights_status", "confidentiality",
            "content_sha256", "rights_evidence", "source_owner",
        )):
            raise ValueError("Indexed passage conflicts with its authorized source.")
    if not 1 <= len(question.strip()) <= 600:
        raise ValueError("Enter a question of 1–600 characters.")
    matches = HybridLexicalIndex(chunks).search(question)
    return {"status": "EVIDENCE_ONLY" if matches else "INSUFFICIENT_EVIDENCE",
            "evidence": [{key: row.get(key) for key in ("chunk_id", "title", "source_reference", "page",
                          "region", "ocr_confidence", "text")} for row in matches]}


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
    approved_parser = sub.add_parser("query-approved", help="locally search a separate owner-approved document collection")
    approved_parser.add_argument("--index", type=Path, required=True)
    approved_parser.add_argument("--manifest", type=Path, required=True)
    approved_parser.add_argument("--manifest-sha256", required=True)
    approved_parser.add_argument("--question", required=True)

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
    if args.command == "query-approved":
        try:
            result = approved_library_search(args.index, args.manifest, args.manifest_sha256, args.question)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
