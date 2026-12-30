"""Build a NEW offline E5 sidecar; never overwrites an existing index or corpus."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np

from src.rag.ingest import load_chunks, sha256_file
from src.rag.manufacturing import DEFAULT_INDEX, ManufacturingDocuments
from src.rag.multilingual import EncoderClient, MODEL_ID, MODEL_REVISION, model_fingerprints


def main(client_factory=EncoderClient, worker_file=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new versioned index folder. Existing indexes are never overwritten.")
    ManufacturingDocuments(args.source)  # All source rights, page and guidance checks stay mandatory.
    chunks, report = load_chunks(args.source)
    fingerprints = model_fingerprints(MODEL_ID, MODEL_REVISION)
    client = client_factory(timeout=600)  # Batch indexing, distinct from interactive query deadlines.
    try:
        result = client.request({"op": "encode", "kind": "passage", "texts": [row["text"] for row in chunks]})
        args.output.mkdir(parents=True, exist_ok=False)
        np.save(args.output / "vectors.npy", np.asarray(result["vectors"], dtype=np.float32), allow_pickle=False)
        np.save(args.output / "owners.npy", np.asarray(result["owners"], dtype=np.int32), allow_pickle=False)
        manifest = {"schema": "manufacturing-e5-index-v1", "created_utc": datetime.now(timezone.utc).isoformat(),
                    "model_id": MODEL_ID, "model_revision": MODEL_REVISION, "model_sha256": fingerprints,
                    "source_manifest_sha256": report["source_manifest_sha256"],
                    "chunks_sha256": report["chunks_sha256"], "chunk_ids": [r["chunk_id"] for r in chunks],
                    "pooling": "attention-masked mean, L2", "prefixes": ["query: ", "passage: "],
                    "max_tokens": 512, "overlap_tokens": 64, "dimension": 384,
                    "chunk_count": len(chunks), "window_count": len(result["vectors"]), "runtime": client.runtime,
                    "builder_sha256": sha256_file(Path(__file__)),
                    "worker_sha256": sha256_file(worker_file or Path(__file__).resolve().parents[1] / "src/rag/embedding_worker.py"),
                    "files_sha256": {name: sha256_file(args.output / name) for name in ("vectors.npy", "owners.npy")},
                    "network": False, "training": False, "generative_model": False}
        (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(json.dumps({"index": str(args.output), "chunks": len(chunks), "windows": len(result["vectors"])}))
    finally:
        client.close()


if __name__ == "__main__":
    main()
