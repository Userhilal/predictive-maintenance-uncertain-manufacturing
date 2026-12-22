"""Validate the picture model beyond its single held-out part. Nothing here changes the served package.

Protocol, fixed before the first run:
1. Repeat the whole training procedure (regularization, anomaly cuts, type cut) in nested, grouped
   cross-validation on all 219 pictures: 10 repeats of 5 outer folds. Every picture is scored by models
   that never saw it or its near-duplicates. This measures the procedure, not the served package.
2. Run the same procedure on file properties alone (size, shape, format, sharpness, light). If it does as well
   as the model, the model may be reading how the collection was built.
3. Apply six mild edits to the 66 held-out pictures and count changed answers of the served package.
4. Show the served package local pictures that are not industrial parts, and count refusals.
No result is used to choose a model, a threshold or a picture. Only totals leave this computer.
"""
import argparse
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from joblib import Parallel, delayed
from PIL import Image, ImageEnhance, ImageOps
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold
from threadpoolctl import threadpool_limits

from src import registry
from .defects import DefectInspector
from .numpy_clip import ImageEncoder, pixels
from .quality import measure
from .train_defects import GRID, SEED, choose, groups, load, model

OUTPUT = registry.ROOT / "docs/modeling/vision_validation.json"
REPEATS, FOLDS, DRAWS = 10, 5, 5000


def jpeg(image, quality):
    stream = io.BytesIO()
    image.save(stream, "JPEG", quality=quality)
    return Image.open(io.BytesIO(stream.getvalue())).convert("RGB")


EDITS = {
    "mirrored": ImageOps.mirror,
    "jpeg_quality_60": lambda image: jpeg(image, 60),
    "three_quarter_size": lambda image: image.resize([max(1, round(side * .75)) for side in image.size]),
    "15_percent_darker": lambda image: ImageEnhance.Brightness(image).enhance(.85),
    "15_percent_brighter": lambda image: ImageEnhance.Brightness(image).enhance(1.15),
    "5_percent_border_cropped": lambda image: ImageOps.crop(image, round(min(image.size) * .05)),
}


def outcomes(y, normal, scores, cut, cuts):
    """Per-picture results of the served decision rules. NaN means that a measure does not apply."""
    predicted, raised = scores.argmax(axis=1), 1 - scores[:, normal]
    anomaly = y != normal
    # As in the application, a type is shown only for a flagged picture.
    defects = np.delete(scores, normal, axis=1)
    label = np.delete(np.arange(scores.shape[1]), normal)[defects.argmax(axis=1)]
    shown = (raised >= cuts[1]) & (defects.max(axis=1) >= cut)
    return {
        "accuracy": (predicted == y).astype(float),
        "anomaly_flagged": np.where(anomaly, raised >= cuts[1], np.nan),
        "normal_cleared": np.where(anomaly, np.nan, raised < cuts[0]),
        "inconclusive": ((raised >= cuts[0]) & (raised < cuts[1])).astype(float),
        "type_shown": shown.astype(float),
        "type_right_when_shown": np.where(shown, label == y, np.nan),
        "anomaly_score": raised,
    }


def outer_fold(x, y, group, normal, fit, rest, standardize):
    train, held = x[fit], x[rest]
    if standardize:
        mean, scale = train.mean(axis=0), train.std(axis=0) + 1e-9
        train, held = (train - mean) / scale, (held - mean) / scale
    chosen = choose(train, y[fit], group[fit], normal)
    scores = model(chosen["C"]).fit(train, y[fit]).predict_proba(held)
    return rest, scores.argmax(axis=1), outcomes(y[rest], normal, scores, chosen["cut"], chosen["cuts"]), chosen["C"]


def nested(x, y, group, normal, standardize=False):
    jobs = [(repeat, fit, rest) for repeat in range(REPEATS) for fit, rest in
            StratifiedGroupKFold(FOLDS, shuffle=True, random_state=SEED + repeat).split(x, y, group)]
    with threadpool_limits(1):
        done = Parallel(4, prefer="threads")(
            delayed(outer_fold)(x, y, group, normal, fit, rest, standardize) for _, fit, rest in jobs)
    table, predicted, used = {}, np.zeros((REPEATS, len(y)), int), []
    for (repeat, _, _), (rest, labels, result, c) in zip(jobs, done, strict=True):
        predicted[repeat, rest] = labels
        used.append(c)
        for name, values in result.items():
            table.setdefault(name, np.full((REPEATS, len(y)), np.nan))[repeat, rest] = values
    return table, predicted, used


def average(values, weight=None):
    """Average over applicable cells. A weight counts how often a picture was drawn."""
    weight = np.ones(values.shape[1]) if weight is None else weight
    applies = ~np.isnan(values)
    total = (applies * weight).sum()
    return float((np.nan_to_num(values) * weight).sum() / total) if total else float("nan")


def estimate(values, group):
    """Mean over repeats, its range across repeats, and a 95% interval that resamples groups of pictures."""
    rng, members = np.random.default_rng(SEED), np.unique(group, return_inverse=True)[1]
    draws = [average(values, np.bincount(rng.integers(0, members.max() + 1, members.max() + 1),
                                         minlength=members.max() + 1)[members]) for _ in range(DRAWS)]
    each = [average(row[None]) for row in values]
    return {"mean": round(average(values), 4), "95ci": np.round(np.nanquantile(draws, [.025, .975]), 4).tolist(),
            "repeats_min_max": [round(float(np.nanmin(each)), 4), round(float(np.nanmax(each)), 4)]}


def procedure_report(x, y, group, classes, normal, subset=None, standardize=False):
    table, predicted, used = nested(x, y, group, normal, standardize)
    score = table.pop("anomaly_score")
    anomaly = (y != normal).astype(float)
    report = {name: estimate(values, group) for name, values in table.items()}
    report["macro_f1"] = round(float(np.mean([f1_score(y, row, average="macro") for row in predicted])), 4)
    report["recall_by_class"] = {name: estimate(np.where(y == i, predicted == i, np.nan), group)
                                 for i, name in enumerate(classes)}
    report["brier"] = {"anomaly_score": round(float(((score - anomaly) ** 2).mean()), 4),
                       "constant_share_of_anomalies": round(float(anomaly.mean() * (1 - anomaly.mean())), 4)}
    report["chosen_C_counts"] = {str(c): used.count(c) for c in GRID if c in used}
    if subset is not None:
        report["photographs_only"] = {"pictures": int(subset.sum())} | {
            name: estimate(np.where(subset, values, np.nan), group) for name, values in table.items()
            if name in ("accuracy", "anomaly_flagged", "normal_cleared")}
    return report, table


def answer(inspector, image):
    result = inspector.inspect(image, sensitivity=False)
    return result["status"], result["label"]


def stability(inspector, images):
    original = [answer(inspector, image) for image in images]
    decided = {"VISIBLE_ANOMALY", "NO_VISIBLE_ANOMALY"}
    report = {}
    for name, edit in EDITS.items():
        after = [answer(inspector, edit(image)) for image in images]
        report[name] = {
            "same_answer": sum(a[0] == b[0] for a, b in zip(original, after, strict=True)),
            "anomaly_reversed": sum(a[0] != b[0] and {a[0], b[0]} == decided for a, b in zip(original, after, strict=True)),
            "same_type": sum(a[1] == b[1] for a, b in zip(original, after, strict=True))}
    return {"pictures": len(images), "edits": report}


def refusals(inspector, folders):
    report = {}
    for name, folder in folders.items():
        counts = {}
        for path in sorted(p for p in Path(folder).rglob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png")):
            with Image.open(path) as image:
                image.thumbnail((1600, 1600))
                status = answer(inspector, image.convert("RGB"))[0]
            counts[status] = counts.get(status, 0) + 1
        report[name] = {"pictures": sum(counts.values()), "answers": counts}
    return report


def validate(archive, unrelated, output=OUTPUT):
    rows, is_photo = load(archive)
    folder, digest = registry.entry("vision_defects")
    inspector, encoder, images, properties = DefectInspector(folder, digest), ImageEncoder(), [], []
    with ZipFile(archive) as source:
        for row in rows:
            with Image.open(io.BytesIO(source.read(row["original_zip_member_path"]))) as image:
                kind, image = image.format, image.convert("RGB")
            images.append(image)
            properties.append([np.log(image.width), np.log(image.height), image.width / image.height,
                               float(kind == "PNG"), float(kind == "WEBP"), *measure(image).values()])
    x = np.concatenate([encoder(np.stack([pixels(image) for image in images[i:i + 16]])) for i in range(0, len(images), 16)])
    classes = inspector.package["classes"]
    y = np.array([classes.index(row["original_folder_class"]) for row in rows])
    group, normal = groups(x), inspector.normal
    served, table = procedure_report(x, y, group, classes, normal, is_photo)
    files, baseline = procedure_report(np.array(properties), y, group, classes, normal, standardize=True)
    held = set(inspector.package["data"]["test_image_sha256"])
    report = {
        "schema": "vision-validation-v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "served_package_sha256": digest, "protocol": __doc__.split("\n\n")[1],
        "pictures": len(rows), "groups": len(set(group.tolist())), "normal_pictures": int((y == normal).sum()),
        "majority_class_share": round(float(np.bincount(y).max() / len(y)), 4), "repeats": REPEATS, "outer_folds": FOLDS,
        "procedure": served, "file_properties_only": files,
        "accuracy_gain_over_file_properties": estimate(table["accuracy"] - baseline["accuracy"], group),
        "stability_of_served_package": stability(
            inspector, [image for image, row in zip(images, rows, strict=True) if row["original_image_sha256"] in held]),
        "pictures_that_are_not_parts": refusals(inspector, unrelated),
        "labels": "Publisher folder names. No expert verified any label.",
        "rights": "Individual picture rights are unverified. Pictures and embeddings stay local.",
    }
    Path(output).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--unrelated", nargs=2, action="append", default=[], metavar=("NAME", "FOLDER"),
                        help="local folder of pictures that are not industrial parts")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    print(json.dumps(validate(args.archive, dict(args.unrelated), args.output), indent=1))
