"""Run the unchanged visual model on photographs it has never seen, taken from the public manuals already on this computer.

The list below was fixed before any score was computed. The only truth is what each printed caption says: two captions name a
damage, the others say nothing about the condition of the part. This is a check of behaviour, not a measure of performance.
The pictures stay outside Git: only their page, SHA-256 and result are written.

    rag_env/.venv/Scripts/python.exe -m scripts.check_unseen_pictures --extract data/processed/unseen_pictures
    .venv/Scripts/python.exe -m scripts.check_unseen_pictures --pictures data/processed/unseen_pictures --output docs/modeling/vision_unseen_pictures.json
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent.parent
MANUALS = ROOT / "data/processed/rag/manufacturing/corpus"
ARCHIVE = ROOT / "data/raw/industrial_fault_images.zip"
PHASH_LIMIT = 6  # Bits that differ between two pictures counted as copies.
DAMAGE, SILENT = "DAMAGE_NAMED_IN_THE_CAPTION", "CONDITION_NOT_STATED"
# Manual, page, picture number in the PDF, part of the page scan to keep, component, what the caption says.
PICTURES = [
    ("OM_9", 45, 192, None, "Joint de bride", "Failed gasket on blind flange", DAMAGE),
    ("OM_9", 84, 307, None, "Batterie de refroidissement", "Cooling coil requiring cleaning", DAMAGE),
    ("OM_9", 84, 308, None, "Registre d'air bloqué par une pince", "Damper quick fix – not recommended", SILENT),
    ("nbsir77-1423", 17, 78, (178, 61, 699, 825), "Perceuse instrumentée", "Figure 1: Drill press", SILENT),
    ("nbsir77-1423", 18, 83, (111, 135, 697, 652), "Roue dentée et poulies de perceuse", "Figure 2: Drill spindle-speed instrumentation", SILENT),
    ("nbsir77-1423", 19, 88, (180, 84, 698, 843), "Broche de perceuse", "Figure 3: Displacement-measuring instrumentation", SILENT),
    ("nbsir77-1423", 20, 93, (252, 433, 720, 757), "Montage de mesure d'effort", "Figure 4: Force-and-torque measuring fixture", SILENT),
    ("nbsir77-1423", 21, 98, (166, 55, 674, 811), "Montage de mesure d'effort, second modèle", "Figure 5: Force-and-torque measuring fixture", SILENT),
]


def name(manual, page, number):
    return f"{manual}_p{page:03}_{number}.png"


def extract(folder):
    import pymupdf

    folder.mkdir(parents=True, exist_ok=True)
    for manual, page, number, box, *_ in PICTURES:
        with pymupdf.open(MANUALS / f"{manual}.pdf") as document:
            if number not in {row[0] for row in document[page - 1].get_images(full=True)}:
                raise ValueError(f"Picture {number} is not on page {page} of {manual}.")
            picture = pymupdf.Pixmap(document, number)
            if picture.n - picture.alpha != 3:
                picture = pymupdf.Pixmap(pymupdf.csRGB, picture)
            if picture.alpha:
                picture = pymupdf.Pixmap(picture, 0)
            if box:  # The photograph alone, without the white margin of the scanned page.
                part = pymupdf.Pixmap(picture.colorspace, pymupdf.IRect(*box), False)
                part.copy(picture, pymupdf.IRect(*box))
                picture = part
            picture.save(folder / name(manual, page, number))


def corpus():
    """Every picture of the Kaggle archive, training and reserved parts alike."""
    from PIL import Image, ImageOps

    with ZipFile(ARCHIVE) as archive:
        for member in archive.namelist():
            if Path(member).suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
                data = archive.read(member)
                yield hashlib.sha256(data).hexdigest(), ImageOps.exif_transpose(Image.open(BytesIO(data))).convert("RGB")


def check(folder):
    import numpy as np
    from PIL import Image

    from src import registry
    from src.integration.vision import ARCHIVE_SHA256
    from src.prediction.vision.audit import phash
    from src.prediction.vision.defects import DUPLICATE_COSINE, DefectInspector
    from src.prediction.vision.numpy_clip import pixels
    from src.rag.ingest import sha256_file

    if sha256_file(ARCHIVE) != ARCHIVE_SHA256:
        raise ValueError("The Kaggle ZIP does not match the pinned original archive.")
    path, digest = registry.entry("vision_defects")
    inspector = DefectInspector(path, digest)
    known, prints, arrays = set(), [], []
    for sha256, image in corpus():
        known.add(sha256)
        prints.append(phash(image))
        arrays.append(pixels(image))
    embeddings = np.concatenate([inspector.encoder(np.stack(arrays[start:start + 16])) for start in range(0, len(arrays), 16)])
    rows = []
    for manual, page, number, box, component, caption, truth in PICTURES:
        data = (folder / name(manual, page, number)).read_bytes()
        with Image.open(BytesIO(data)) as opened:
            image = opened.convert("RGB")
        exact = hashlib.sha256(data).hexdigest()
        bits = min((phash(image) ^ other).bit_count() for other in prints)
        cosine = float((inspector.encoder(pixels(image)[None]) @ embeddings.T).max())
        duplicate = exact in known or bits <= PHASH_LIMIT or cosine > DUPLICATE_COSINE
        result = inspector.inspect(image)
        rows.append({"manual": manual, "page": page, "component": component, "caption": caption, "truth": truth, "sha256": exact, "size": list(image.size),
                     "cropped_from_page_scan": bool(box), "closest_corpus_picture": {"phash_bits": bits, "cosine": round(cosine, 4)}, "duplicate": duplicate,
                     "result": {key: result[key] for key in ("status", "label", "anomaly_score", "scope_similarity", "quality", "message")}})
    fresh = [row for row in rows if not row["duplicate"]]
    named = [row for row in fresh if row["truth"] == DAMAGE]
    return {"created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "package_sha256": digest, "archive_sha256": ARCHIVE_SHA256,
            "corpus_pictures": len(prints), "duplicate_rule": {"sha256": "identical", "phash_bits_at_most": PHASH_LIMIT, "cosine_above": DUPLICATE_COSINE},
            "pictures": len(rows), "duplicates": len(rows) - len(fresh),
            "answers": {status: sum(row["result"]["status"] == status for row in fresh) for status in sorted({row["result"]["status"] for row in fresh})},
            "damage_named": len(named), "damage_named_and_flagged": sum(row["result"]["status"] == "VISIBLE_ANOMALY" for row in named),
            "limits": ["Two captions name a damage. No caption certifies a sound part, so false alarms cannot be counted.",
                       "Eight pictures are too few for a rate. The reserved test of the model remains the reference.",
                       "The drill photographs are old black-and-white prints, unlike most of the training pictures."], "rows": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--extract", type=Path)
    parser.add_argument("--pictures", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.extract:
        extract(args.extract)
        return
    if not (args.pictures and args.output):
        parser.error("--pictures and --output go together")
    report = check(args.pictures)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for row in report["rows"]:
        print(row["manual"], row["page"], row["component"], row["closest_corpus_picture"], row["result"]["status"], row["result"]["label"], row["result"]["anomaly_score"])


if __name__ == "__main__":
    main()
