"""Train the independent visual classifier on the authenticated Kaggle archive.

Labels are the publisher's folder names, never verified by an expert. Protocol fixed first:
- Quarantined and duplicate pictures are excluded, near-duplicates stay on one side of the split.
- A grouped, stratified 30% test part is scored once with everything frozen.
- Regularization, the abstention cut and the picture-scope limits come from the other 70%.
"""
import argparse
import csv
import io
import json
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from joblib import Parallel, delayed
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import StratifiedGroupKFold
from threadpoolctl import threadpool_limits

from src.integration.vision import ARCHIVE_SHA256
from src.manufacturing.train_modes import interval
from src.rag.ingest import sha256_file
from .numpy_clip import DEFAULT_WEIGHTS, REPOSITORY, REVISION, WEIGHTS_SHA256, ImageEncoder, pixels
from .quality import measure

ROOT = Path(__file__).resolve().parents[3]
CANDIDATES = ROOT / "data/processed/stage3_cleaning/image_provisional_candidates_219.csv"
MEDIA = ROOT / "AI4I_Kaggle_corrected/media_review_225.csv"
OUTPUT = ROOT / "data/processed/vision_defects_v1"
SEED, DUPLICATE_COSINE = 42, 0.95
GRID = (0.1, 0.3, 1.0, 3.0, 10.0, 30.0)
TARGET_SELECTIVE_ACCURACY = 0.80


def groups(embeddings):
    """Connect pictures whose embeddings are nearly identical."""
    parent = list(range(len(embeddings)))

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for i, j in np.argwhere(np.triu(embeddings @ embeddings.T, 1) > DUPLICATE_COSINE):
        parent[root(j)] = root(i)
    return np.array([root(i) for i in range(len(embeddings))])


def model(c):
    return LogisticRegression(C=c, class_weight="balanced", max_iter=5000)


def cross_scores(x, y, group, c, folds=5):
    out = np.zeros((len(y), len(set(y))))
    for fit, rest in StratifiedGroupKFold(folds, shuffle=True, random_state=SEED).split(x, y, group):
        out[rest] = model(c).fit(x[fit], y[fit]).predict_proba(x[rest])
    return out


def scope_similarity(x, group):
    """Best cosine similarity of each development picture to any picture outside its group."""
    similarity = x @ x.T
    similarity[group[:, None] == group[None]] = -1
    return similarity.max(axis=1)


def anomaly_cuts(anomaly_score, is_anomaly):
    """Bound both errors at 10% on development data: normal flagged, and anomaly cleared."""
    low = float(np.quantile(anomaly_score[is_anomaly], 0.10))
    high = float(np.quantile(anomaly_score[~is_anomaly], 0.90))
    return (low, high) if low < high else ((low + high) / 2,) * 2


def choose(x, y, group, normal, jobs=1):
    """Pick the regularization, the type cut and the two anomaly cuts from grouped folds of the given pictures."""
    # One BLAS thread per small fit. Letting each fit use every core is far slower.
    with threadpool_limits(1):
        crossed = dict(zip(GRID, Parallel(jobs, prefer="threads")(
            delayed(cross_scores)(x, y, group, c) for c in GRID), strict=True))
    search = {c: float(f1_score(y, scores.argmax(axis=1), average="macro")) for c, scores in crossed.items()}
    best = max(search, key=search.get)
    scores = crossed[best]
    top, right = scores.max(axis=1), scores.argmax(axis=1) == y
    enough = [c for c in np.sort(top) if right[top >= c].mean() >= TARGET_SELECTIVE_ACCURACY]
    return {"C": best, "search": search, "scores": scores, "cut": float(min(enough)) if enough else 1.0,
            "cuts": anomaly_cuts(1 - scores[:, normal], y != normal)}


def load(archive):
    """List the retained pictures and which of them are photographs."""
    if sha256_file(archive) != ARCHIVE_SHA256:
        raise ValueError("The Kaggle ZIP does not match the pinned original archive.")
    with CANDIDATES.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    with MEDIA.open(encoding="utf-8-sig", newline="") as stream:
        media = {row["image_id"]: row["media_review"] for row in csv.DictReader(stream)}
    return rows, np.array([media[row["original_image_sha256"]] == "PHOTO_APPEARANCE" for row in rows])


def summary(classes, y, scores, cut, cuts):
    predicted, best = scores.argmax(axis=1), scores.max(axis=1)
    normal = classes.index("Normal condition")
    kept = best >= cut
    p, r, f, n = precision_recall_fscore_support(y, predicted, labels=range(len(classes)), zero_division=0)
    anomaly, flagged = y != normal, predicted != normal
    correct = int((predicted == y).sum())
    score = 1 - scores[:, normal]
    raised, cleared = score >= cuts[1], score < cuts[0]
    return {
        "images": len(y), "accuracy": correct / len(y), "accuracy_95ci": interval(correct, len(y)),
        "macro_f1": float(f1_score(y, predicted, average="macro", zero_division=0)),
        "majority_baseline_accuracy": float(np.bincount(y).max() / len(y)),
        "per_class": {name: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]),
                             "images": int(n[i])} for i, name in enumerate(classes)},
        "confusion_rows_true": confusion_matrix(y, predicted, labels=range(len(classes))).tolist(),
        "anomaly_vs_normal": {
            "recall": float((flagged & anomaly).sum() / anomaly.sum()),
            "recall_95ci": interval(int((flagged & anomaly).sum()), int(anomaly.sum())),
            "normal_correct": float((~flagged & ~anomaly).sum() / (~anomaly).sum()),
            "normal_correct_95ci": interval(int((~flagged & ~anomaly).sum()), int((~anomaly).sum()))},
        "served_anomaly_decision": {
            "flagged": int(raised.sum()), "cleared": int(cleared.sum()),
            "inconclusive": int((~raised & ~cleared).sum()),
            "anomaly_flagged": int((raised & anomaly).sum()), "anomaly_cleared": int((cleared & anomaly).sum()),
            "normal_flagged": int((raised & ~anomaly).sum()), "normal_cleared": int((cleared & ~anomaly).sum()),
            "anomaly_flagged_95ci": interval(int((raised & anomaly).sum()), int(anomaly.sum())),
            "normal_flagged_95ci": interval(int((raised & ~anomaly).sum()), int((~anomaly).sum()))},
        "served_type_decision": {
            "coverage": float(kept.mean()), "kept": int(kept.sum()),
            "accuracy": float((predicted == y)[kept].mean()) if kept.any() else None,
            "accuracy_95ci": interval(int((predicted == y)[kept].sum()), int(kept.sum()))},
    }


def train(archive, output=OUTPUT):
    rows, is_photo = load(archive)
    encoder, batch, quality = ImageEncoder(), [], []
    with ZipFile(archive) as source:
        for row in rows:
            with Image.open(io.BytesIO(source.read(row["original_zip_member_path"]))) as image:
                image = image.convert("RGB")
                batch.append(pixels(image))
                quality.append(measure(image))
    x = np.concatenate([encoder(np.stack(batch[i:i + 16])) for i in range(0, len(batch), 16)])
    classes = sorted({row["original_folder_class"] for row in rows})
    y = np.array([classes.index(row["original_folder_class"]) for row in rows])
    group = groups(x)
    # Three of ten folds form the test part.
    folds = list(StratifiedGroupKFold(10, shuffle=True, random_state=SEED).split(x, y, group))
    test = np.sort(np.concatenate([rest for _, rest in folds[:3]]))
    dev = np.setdiff1d(np.arange(len(y)), test)
    normal = classes.index("Normal condition")
    chosen = choose(x[dev], y[dev], group[dev], normal, jobs=4)
    best_c, search, oof, cut, pair = (chosen[key] for key in ("C", "search", "scores", "cut", "cuts"))
    top = oof.max(axis=1)
    with threadpool_limits(1):
        fitted = model(best_c).fit(x[dev], y[dev])
    held = fitted.predict_proba(x[test])
    photo = is_photo[test]
    measures = {name: np.array([q[name] for q in quality])[dev] for name in quality[0]}

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = output / stamp
    folder.mkdir(parents=True)
    np.savez(folder / "classifier.npz", coef=fitted.coef_, intercept=fitted.intercept_,
             references=x[dev].astype("float32"))
    report = {
        "schema": "vision-defect-package-v1", "run_id": stamp, "status": "EXPLORATORY_RESEARCH_ONLY",
        "classes": classes, "normal_class": "Normal condition",
        "encoder": {"repository": REPOSITORY, "revision": REVISION, "weights_sha256": WEIGHTS_SHA256,
                    "runtime": "NumPy image tower", "fine_tuned": False},
        "classifier": {"kind": "class-balanced logistic regression on frozen embeddings", "C": best_c},
        "anomaly_decision": {"clear_below": pair[0], "flag_from": pair[1],
                             "rule": "At most 10% of normal pictures flagged and 10% of anomalies cleared, "
                                     "measured out of fold on development pictures",
                             "disclosure": "This two-step rule was adopted after a first look at the test part. "
                                           "The classifier, split and regularization did not change."},
        "abstention": {"minimum_score": cut, "rule": "Smallest cut reaching 80% out-of-fold accuracy",
                       "development_coverage": float((top >= cut).mean())},
        "scope": {"minimum_similarity": float(np.quantile(scope_similarity(x[dev], group[dev]), 0.02)),
                  "rule": "2nd percentile of nearest-neighbor similarity between development pictures"},
        "quality": {"minimum_short_side": 96,
                    "minimum_sharpness": float(np.quantile(measures["sharpness"], 0.01)),
                    "brightness": [float(np.quantile(measures["brightness"], q)) for q in (0.005, 0.995)],
                    "minimum_contrast": float(np.quantile(measures["contrast"], 0.01)),
                    "rule": "Tails of the development pictures, plus a fixed minimum size"},
        "development": {"images": len(dev), "macro_f1_by_C": search, "out_of_fold": summary(classes, y[dev], oof, cut, pair)},
        "test": summary(classes, y[test], held, cut, pair),
        "test_photographs_only": summary(classes, y[test][photo], held[photo], cut, pair),
        "data": {
            "source": "Kaggle zara2099/industrial-machinery-fault-image-dataset", "archive_sha256": ARCHIVE_SHA256,
            "original_images": 234, "distinct_images": 225, "used_images": len(rows),
            "candidates_sha256": sha256_file(CANDIDATES),
            "class_counts": {name: int((y == i).sum()) for i, name in enumerate(classes)},
            "near_duplicate_groups": int(len(rows) - len(set(group.tolist()))),
            "groups_shared_between_parts": len(set(group[dev]) & set(group[test])),
            "test_image_sha256": [rows[i]["original_image_sha256"] for i in test],
            "label_provenance": "Publisher folder names. No expert verified any label.",
            "rights": "Collection listed as CC0 on Kaggle. Individual picture rights are unverified, so "
                      "pictures and embeddings stay local.",
            "linked_to_ai4i": False},
        "localization": "NOT_SUPPORTED. The archive has no region annotations.",
        "runtime": {"python": sys.version.split()[0],
                    **{name: version(name) for name in ("numpy", "scikit-learn", "pillow")}},
        "files": {"classifier.npz": sha256_file(folder / "classifier.npz")},
    }
    (folder / "package.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return folder, report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    path, result = train(parser.parse_args().archive)
    print(json.dumps({"package": str(path), "package_sha256": sha256_file(path / "package.json"),
                      **{k: result[k] for k in ("anomaly_decision", "abstention")},
                      "test": {k: result["test"][k] for k in ("accuracy", "macro_f1", "anomaly_vs_normal",
                                                              "served_anomaly_decision", "served_type_decision")},
                      "development": result["development"]["out_of_fold"]["served_anomaly_decision"],
                      "photographs": result["test_photographs_only"]["served_anomaly_decision"]}, indent=1))
