"""Offline OpenCLIP matching against the owner's verified normal reference bank."""
import argparse
import hashlib
import json
from pathlib import Path

from src.rag.cli import _ignored_output


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_image(path, expected):
    with path.open("rb") as stream:
        data = stream.read(4 * 1024 * 1024 + 1)
    if len(data) > 4 * 1024 * 1024 or digest(data) != expected:
        raise ValueError("Image size or original authorization fingerprint differs.")
    return data


def manifest_rows(manifest, pin):
    data = manifest.read_bytes()
    if digest(data) != pin.lower():
        raise PermissionError("The reference bank does not match its out-of-band approval fingerprint.")
    approved = json.loads(data)
    references = approved.get("references")
    if (approved.get("scope") != "OWNER_APPROVED_LOCAL_OPENCLIP_NORMAL_BANK"
            or not isinstance(approved.get("equipment_family"), str) or not approved["equipment_family"].strip()
            or not isinstance(references, list) or not 3 <= len(references) <= 32):
        raise ValueError("Supply a local normal reference approval for 3–32 independently verified images.")
    root = manifest.resolve().parent
    hashes = set()
    for row in references:
        path = (root / row["path"]).resolve(strict=True)
        if (not path.is_relative_to(root) or row.get("normal_confirmed") is not True
                or not isinstance(row.get("rights_reference"), str) or not row["rights_reference"].strip()
                or row["sha256"] in hashes):
            raise PermissionError("Each normal reference requires explicit provenance and nonduplicated local rights.")
        hashes.add(row["sha256"])
        yield row, read_image(path, row["sha256"])


def batched_embeddings(encoder, images):
    import numpy as np

    return np.concatenate([encoder.images(images[start:start + 8]) for start in range(0, len(images), 8)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--query", type=Path, required=True)
    parser.add_argument("--query-sha256", required=True)
    parser.add_argument("--confirm-query-rights", action="store_true")
    parser.add_argument("--model-folder", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    _ignored_output(args.report)
    if not args.confirm_query_rights or args.report.exists():
        parser.error("Explicit local query rights and a new report path are required.")
    try:
        rows = list(manifest_rows(args.manifest, args.manifest_sha256))
        query = read_image(args.query, args.query_sha256.lower())
        from src.prediction.vision.encoder import Encoder, MODEL, REV
        from src.prediction.vision.preprocessing import decode, describe
        image = decode(query)
        quality = describe(query, image)
        eligible = [(row, decode(data)) for row, data in rows if row["sha256"] != quality["sha256"]]
        matches = []
        if len(eligible) >= 3 and min(quality["size"]) >= 96 and quality["contrast"] >= 10:
            encoder = Encoder(args.model_folder)
            vectors = batched_embeddings(encoder, [image, *(picture for _, picture in eligible)])
            scores = vectors[1:] @ vectors[0]
            ordered = sorted(range(len(eligible)), key=lambda i: (-float(scores[i]), eligible[i][0]["sha256"]))
            matches = [{"sha256": eligible[i][0]["sha256"], "rights_reference": eligible[i][0]["rights_reference"],
                        "cosine": float(scores[i])} for i in ordered[:3]]
        result = {"status": "EXPLORATORY_MATCHES" if matches else "ABSTAIN_QUALITY_OR_REFERENCE_SUPPORT",
                  "model": MODEL, "revision": REV, "query_sha256": quality["sha256"],
                  "manifest_sha256": args.manifest_sha256, "quality": {k: quality[k] for k in ("size", "brightness", "contrast")},
                  "top_matches": matches, "top_two_margin": matches[0]["cosine"] - matches[1]["cosine"] if len(matches) > 1 else None,
                  "diagnostic_threshold_established": False, "technical_confirmation_required": True}
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(result["status"], args.report)


if __name__ == "__main__":
    main()
