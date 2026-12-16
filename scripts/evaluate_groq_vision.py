"""Record one explicitly authorized owner-local Groq Vision acceptance request."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from src.integration.vision import FORMATS, MAX_IMAGE_BYTES, Vision
from src.rag.cli import _ignored_output
from src.rag.groq import GroqError, configure_groq
from src.rag.ingest import sha256_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--mime", required=True, choices=FORMATS)
    parser.add_argument("--authorized-sha256", required=True)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--confirm-owner-cloud-permission", action="store_true")
    args = parser.parse_args()
    _ignored_output(args.report)
    if (not args.confirm_owner_cloud_permission or os.getenv("GROQ_ALLOW_IMAGE_UPLOADS") != "1"
            or not 0 < args.image.stat().st_size <= MAX_IMAGE_BYTES
            or sha256_file(args.image) != args.authorized_sha256.lower() or args.report.exists()):
        parser.error("Require a new report path, an exact authorized image hash, and explicit owner cloud permission.")
    models, states = configure_groq()
    if "vision" not in models:
        parser.error(f"Vision model unavailable: {states['vision']['state']}.")
    vision = Vision(model=models["vision"], allow_uploads=True)
    data = args.image.read_bytes()
    import hashlib
    if hashlib.sha256(data).hexdigest() != args.authorized_sha256.lower():
        parser.error("Authorized image bytes changed.")
    started = perf_counter()
    try:
        result = vision.upload(data, args.mime, analyze=True, consent=True)
        result.pop("preview")
    except (ValueError, PermissionError, GroqError) as exc:
        result = {"status": "ACCEPTANCE_FAILED", "reason": str(exc)}
    result.update(model=models["vision"].model, authorized_image_sha256=args.authorized_sha256.lower(),
                  latency_ms=round((perf_counter() - started) * 1000, 1),
                  created_utc=datetime.now(timezone.utc).isoformat(), human_review_required=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(result["status"], args.report)
    raise SystemExit(0 if result["status"] == "EXPLORATORY_ANALYSIS" else 1)


if __name__ == "__main__":
    main()
