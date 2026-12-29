"""Recompute, without any training, the facts the scientific audit relies on.

    .venv\\Scripts\\python -m scripts.scientific_audit --archive data/raw/industrial_fault_images.zip

It reads AI4I Train and Validation, the Kaggle archive and the original SCANIA training file. Protected
Test files are never opened. No model, threshold or calibration is fitted, changed or saved.
"""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image

from src.artifacts import SOURCES
from src.manufacturing import ai4i_data
from src.manufacturing.predict import ModePredictor
from src.prediction.scania.c1_rebuild import wilson
from src.rag.ingest import sha256_file
from src.registry import ROOT, entry

WEAR_BINS = (0, 100, 180, 200, 210, 220, 230, 240, 260)


def share(part, whole):
    return {"count": int(part), "of": int(whole), "share": round(part / whole, 4) if whole else None, "wilson_95ci": [max(0.0, limit) for limit in wilson(int(part), int(whole))] if whole else None}


def f1(target, predicted):
    hits = np.sum(target & predicted)
    return round(float(2 * hits / (target.sum() + predicted.sum())), 4) if target.sum() + predicted.sum() else 0.0


def selective_validation(target, folds, threshold, outside):
    """Replay the deployed unanimous-vote policy without changing its threshold."""
    votes = (folds >= threshold).sum(axis=0)
    predicted = votes == len(folds)
    accepted = ~outside & ((votes == 0) | predicted)
    tp = int((accepted & predicted & target).sum())
    fp = int((accepted & predicted & ~target).sum())
    fn = int((accepted & ~predicted & target).sum())
    tn = int((accepted & ~predicted & ~target).sum())
    # Coverage is reported by true class because aggregate coverage masks abstentions on rare failures.
    positives = int(target.sum())
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "abstained_positive": positives - tp - fn, "abstained_negative": len(target) - positives - fp - tn,
            "coverage": share(tp + fp + fn + tn, len(target)),
            "positive_coverage": share(tp + fn, positives),
            "precision_on_alerts": share(tp, tp + fp),
            "recall_among_accepted_positives": share(tp, tp + fn),
            "recall_over_all_positives": share(tp, positives)}


def ai4i():
    blocks, modes = ai4i_data.load(), list(ai4i_data.MODES)
    train, validation = blocks["train"], blocks["validation"]
    keys = {name: [(kind, *row) for kind, row in zip(block["type"], block["values"].tolist(), strict=True)] for name, block in blocks.items()}
    known, result = set(keys["train"]), {}
    neighbours = set(train["udi"].tolist())
    result["leakage"] = {
        "shared_identifiers": len(neighbours & set(validation["udi"].tolist())),
        "validation_rows_with_identical_readings_in_train": sum(key in known for key in keys["validation"]),
        "validation_rows_with_a_direct_neighbour_in_train": share(sum(udi - 1 in neighbours or udi + 1 in neighbours for udi in validation["udi"].tolist()), len(validation["udi"])),
        "reading": "The source is a simulated sequence and the split is random by row. Neighbours share the same tool and close temperatures, "
                   "so Validation measures interpolation inside one simulated run, not a new machine or a later period."}
    order = np.argsort(train["udi"])
    result["leakage"]["correlation_between_consecutive_train_rows"] = {
        field: round(float(np.corrcoef(train["values"][order][:-1, i], train["values"][order][1:, i])[0, 1]), 3) for i, field in enumerate(ai4i_data.FIELDS)}
    predictor = ModePredictor(*entry("ai4i_modes"))
    scores = predictor._scores(validation["type"], validation["values"])
    counts, abstained, selective, sensitivity = {}, {}, {}, {}
    outside = np.array([bool(predictor._outside(row)) for row in validation["values"]])
    for mode, folds in scores.items():
        target = validation["labels"][:, modes.index(mode)] == 1
        threshold = predictor.package["thresholds"][mode]
        predicted = folds.mean(axis=0) >= threshold
        counts[mode] = tuple(int(mask.sum()) for mask in (target & predicted, ~target & predicted, target & ~predicted))
        result_at_threshold = selective_validation(target, folds, threshold, outside)
        selective[mode] = result_at_threshold | {"threshold": threshold}
        abstained[mode] = result_at_threshold["abstained_positive"] + result_at_threshold["abstained_negative"]
        sensitivity[mode] = []
        for factor in (0.9, 1.1):
            perturbed = min(1.0, threshold * factor)
            changed = selective_validation(target, folds, perturbed, outside)
            sensitivity[mode].append({"relative_factor": factor, "threshold": perturbed,
                                      **{key: changed[key] for key in ("tp", "fp", "fn", "tn", "abstained_positive", "abstained_negative")}})
    single = {mode: 2 * hit / (2 * hit + false + missed) for mode, (hit, false, missed) in counts.items()}
    hits, wrong = sum(row[0] for row in counts.values()), sum(row[1] + row[2] for row in counts.values())
    wear_hit, wear_false, wear_missed = counts["TWF"]
    result["frozen_validation"] = {
        "package_sha256": predictor.sha256, "rows": len(validation["udi"]),
        "rule": "Mean member score at the pinned threshold, matching the archived validation protocol. Counts are TP, FP, FN.",
        "out_of_distribution_rows": int(outside.sum()), "served_abstentions_by_mode": abstained,
        "counts": counts, "f1": {mode: round(value, 3) for mode, value in single.items()}, "macro_f1": round(sum(single.values()) / len(counts), 3),
        "micro_f1": round(2 * hits / (2 * hits + wrong), 3), "hamming_loss": round(wrong / (len(counts) * len(validation["udi"])), 4),
        "precision_TWF": share(wear_hit, wear_hit + wear_false), "recall_TWF": share(wear_hit, wear_hit + wear_missed)}
    result["selective_validation"] = {
        "rule": "Reject rows outside training support, then defer a mode when its members disagree. "
                "The sensitivity scenarios perturb the pinned threshold by 10% in either direction for diagnosis only.",
        "interval_warning": "Wilson intervals describe binomial sampling only. Neighbouring rows in this benchmark are dependent.",
        "deployed": selective, "sensitivity_not_for_selection": sensitivity,
    }
    result["published_rules"] = {name: {mode: f1(block["labels"][:, modes.index(mode)] == 1, rule) for mode, rule in
                                        ai4i_data.published_rules(block["type"], block["values"]).items()} for name, block in blocks.items()}
    result["positives"] = {name: dict(zip(modes, map(int, block["labels"].sum(axis=0)), strict=True)) for name, block in blocks.items()}
    result["rows_with_several_modes"] = {name: int(np.sum(block["labels"].sum(axis=1) > 1)) for name, block in blocks.items()}
    # Tool wear: the published label is one random draw between 200 and 240 minutes.
    wear, target = {}, {}
    for name, block in blocks.items():
        wear[name], target[name] = block["values"][:, 4], block["labels"][:, modes.index("TWF")] == 1
    bins = []
    for low, high in zip(WEAR_BINS, WEAR_BINS[1:], strict=False):
        inside = (wear["train"] >= low) & (wear["train"] < high)
        bins.append({"wear_from": low, "wear_below": high, "rows": int(inside.sum()), "tool_wear_failures": int(target["train"][inside].sum()),
                     "share": round(float(target["train"][inside].mean()), 4) if inside.any() else None})
    sweep = {str(limit): f1(target["train"], wear["train"] >= limit) for limit in range(195, 246, 5)}
    best = max(sweep, key=sweep.get)
    other = np.delete(train["values"], 4, axis=1)
    worn = wear["train"] >= 200
    gaps = {field: round(float((other[worn & target["train"], i].mean() - other[worn & ~target["train"], i].mean()) / other[worn, i].std()), 2)
            for i, field in enumerate(ai4i_data.FIELDS[:4])}
    result["tool_wear_failure"] = {
        "train_wear_of_failures": {"minimum": float(wear["train"][target["train"]].min()), "maximum": float(wear["train"][target["train"]].max())},
        "train_rate_by_wear": bins, "train_f1_of_alert_from_wear": sweep,
        "best_wear_only_rule_on_train": {"wear_from": int(best), "train_f1": sweep[best], "validation_f1_read_once": f1(target["validation"], wear["validation"] >= int(best))},
        "standardized_gap_of_other_readings_among_worn_tools": gaps,
        "failures_among_worn_tools": share(target["train"][worn].sum(), worn.sum()),
        "reading": "The benchmark uses a random threshold for wear failure. Its unobserved draw limits what can be inferred from the supplied fields."}
    return result


def difference_hash(image):
    small = np.asarray(image.convert("L").resize((9, 8), Image.Resampling.LANCZOS), dtype=int)
    return (small[:, 1:] > small[:, :-1]).ravel()


def pictures(archive):
    if sha256_file(archive) != SOURCES["Kaggle pictures"][1]:
        raise ValueError("The Kaggle archive differs from the pinned file.")
    rows, seen = [], defaultdict(set)
    with ZipFile(archive) as source:
        for info in source.infolist():
            parts = info.filename.split("/")
            if info.is_dir() or Path(info.filename).suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif", ".bmp"):
                continue
            data = source.read(info)
            digest = hashlib.sha256(data).hexdigest()
            seen[digest].add(parts[-2])
            row = {"folder": parts[-2], "sha256": digest, "bytes": len(data), "hash": None, "size": None, "format": None}
            try:
                with Image.open(io.BytesIO(data)) as image:
                    row |= {"size": image.size, "format": image.format, "hash": difference_hash(image)}
            except OSError:
                pass
            rows.append(row)
    unique = list({row["sha256"]: row for row in rows if row["hash"] is not None}.values())
    near = [(i, j) for i in range(len(unique)) for j in range(i + 1, len(unique)) if np.sum(unique[i]["hash"] != unique[j]["hash"]) <= 6]
    folders = {}
    for folder in sorted({row["folder"] for row in rows}):
        kept = [row for row in unique if row["folder"] == folder]
        folders[folder] = {"files": sum(row["folder"] == folder for row in rows), "distinct": len(kept),
                           "median_width": int(np.median([row["size"][0] for row in kept])), "median_kilobytes": round(float(np.median([row["bytes"] for row in kept])) / 1024, 1),
                           "formats": dict(Counter(row["format"] for row in kept))}
    return {"files": len(rows), "distinct": len(seen), "unreadable_here": sum(row["hash"] is None for row in rows),
            "identical_file_in_two_folders": sum(len(names) > 1 for names in seen.values()),
            "near_duplicate_pairs": len(near), "near_duplicate_pairs_across_folders": sum(unique[i]["folder"] != unique[j]["folder"] for i, j in near),
            "near_duplicate_rule": "64-bit difference hash, at most 6 different bits", "folders": folders,
            "reading": "Folder names are the only labels. Median width and weight are close between folders. This check looks at pixels only: the six groups "
                       "in docs/modeling/vision_defects.md come from CLIP similarity, which also links different pictures of one scene."}


def fleet(repairs=None):
    path, digest = SOURCES["SCANIA training repairs"]
    data = (repairs or ROOT / path).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("The SCANIA training outcomes differ from the pinned file.")
    rows = [(float(row["length_of_study_time_step"]), int(row["in_study_repair"])) for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig")))]
    length, repaired = np.array(rows).T
    survival = json.loads((ROOT / "docs/modeling/scania_holdout_evaluation.json").read_text(encoding="utf-8"))["survival"]["models"]["cox_ph"]["by_horizon"]
    return {"vehicles": len(rows), "recorded_repairs": share(repaired.sum(), len(rows)), "right_censored": share((repaired == 0).sum(), len(rows)),
            "longest_follow_up": float(length.max()), "unknown_at": {str(step): share(((repaired == 0) & (length < step)).sum(), len(rows)) for step in (48, 96, 150, 300)},
            "cox_calibration_from_evidence": [{"horizon": row["horizon"], "mean_predicted": row["mean_predicted"], "observed": row["observed"],
                                               "highest_risk_group": row["risk_groups"][-1]} for row in survival],
            "reading": "The outcome is a recorded repair of an anonymized component. A censored vehicle is not a healthy vehicle, and a repair date is not a failure date."}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--scania-train-dir", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "data/processed/scientific_audit.json")
    args = parser.parse_args()
    repairs = args.scania_train_dir / "train_tte.csv" if args.scania_train_dir else None
    report = {"schema": "scientific-audit-v3", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "models_trained": 0,
              "protected_test_opened": False, "command": "python -m scripts.scientific_audit --archive <archive.zip>",
              "ai4i": ai4i(), "pictures": pictures(args.archive), "scania": fleet(repairs)}
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=1)
        stream.write("\n")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
