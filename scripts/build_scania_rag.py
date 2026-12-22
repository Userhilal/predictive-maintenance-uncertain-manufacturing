"""Build the official SCANIA Version 2 documentation index in ignored storage."""
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from src.rag.ingest import ingest_manifest, load_chunks, sha256_file

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "configs/scania_rag_sources.json"
WORK = ROOT / "data/processed/rag/scania-v2"
INDEX = WORK / "index-groq-v1"


def approved_sources():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def build():
    subprocess.run(["git", "check-ignore", "-q", "data/processed/rag/scania-v2"],
                   cwd=ROOT, check=True)
    if WORK.resolve() != WORK:
        raise ValueError("The corpus workspace must not be redirected")
    corpus = WORK / "corpus"
    corpus.mkdir(parents=True, exist_ok=True)
    for source in approved_sources()["documents"]:
        target = corpus / source["path"]
        if target.exists():
            if sha256_file(target) != source["content_sha256"]:
                raise ValueError(f"Existing source SHA-256 mismatch: {target.name}")
            continue
        with urlopen(source["source_reference"], timeout=30) as response:
            payload = response.read(source["bytes"] + 1)
        if (len(payload) != source["bytes"] or not payload.startswith(b"%PDF-")
                or hashlib.sha256(payload).hexdigest() != source["content_sha256"]):
            raise ValueError(f"Downloaded document failed its identity check: {target.name}")
        with target.open("xb") as output:
            output.write(payload)
    if not INDEX.exists():
        with TemporaryDirectory(dir=WORK) as staging:
            staged = Path(staging) / "index"
            ingest_manifest(MANIFEST, corpus, staged)
            staged.rename(INDEX)
    chunks, report = load_chunks(INDEX)
    if report["source_manifest_sha256"] != sha256_file(MANIFEST):
        raise ValueError("Existing index was built with a different approval manifest")
    print(json.dumps({
        "documents": report["document_count"],
        "pages": len({(chunk["document_id"], chunk["page"]) for chunk in chunks}),
        "chunks": len(chunks),
        "methods": sorted({chunk["extraction_method"] for chunk in chunks}),
        "index_manifest_sha256": sha256_file(INDEX / "index_manifest.json"),
        "index": str(INDEX.relative_to(ROOT)),
    }, indent=2))


if __name__ == "__main__":
    build()
