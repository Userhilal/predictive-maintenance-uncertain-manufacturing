"""Build the approved manufacturing document index in ignored storage.

Run in rag_env. Missing PDFs are fetched only with --download, from the pinned official
addresses, and must match the recorded size and SHA-256. A site may refuse this program: the
message then gives the address to open in a browser and the folder to save the file in.
"""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import urlopen

from src.rag.ingest import ingest_manifest, load_chunks, sha256_file
from src.rag.manufacturing import DEFAULT_INDEX, SOURCES, ManufacturingDocuments

WORK = DEFAULT_INDEX.parent


def build(download=False):
    corpus = WORK / "corpus"
    corpus.mkdir(parents=True, exist_ok=True)
    refused = []
    for source in json.loads(SOURCES.read_text(encoding="utf-8"))["documents"]:
        target = corpus / source["path"]
        if not target.exists():
            if not download:
                raise SystemExit(f"Missing {source['path']}. Rerun with --download to fetch it from "
                                 f"{source['source_reference']}")
            try:
                with urlopen(source["source_reference"], timeout=60) as response:
                    payload = response.read(source["bytes"] + 1)
            except (URLError, TimeoutError) as exc:
                refused.append(f"{source['source_reference']} ({exc})")
                continue
            if hashlib.sha256(payload).hexdigest() != source["content_sha256"]:
                raise ValueError(f"Downloaded document failed its identity check: {target.name}")
            target.write_bytes(payload)
        if sha256_file(target) != source["content_sha256"]:
            raise ValueError(f"Source SHA-256 mismatch: {target.name}")
    if refused:
        raise SystemExit("Not downloaded:\n  " + "\n  ".join(refused) + f"\nOpen each address in a browser, save the PDF under its "
                         f"own name in {corpus}, then rerun this command. Its SHA-256 is checked before use.")
    if not DEFAULT_INDEX.exists():
        with TemporaryDirectory(dir=WORK) as staging:
            staged = Path(staging) / "index"
            # Zero keeps blank scan pages out of OCR. Every other page has a text layer.
            ingest_manifest(SOURCES, corpus, staged, min_native_chars=0)
            staged.rename(DEFAULT_INDEX)
    documents = ManufacturingDocuments()
    chunks, _ = load_chunks(DEFAULT_INDEX)
    print(json.dumps({"documents": len(documents.sources), "chunks": len(chunks),
                      "guidance_quotes_verified": sum(map(len, documents.guidance.values())),
                      "index_manifest_sha256": sha256_file(DEFAULT_INDEX / "index_manifest.json")}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    build(parser.parse_args().download)
