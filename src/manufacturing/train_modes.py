"""Train and evaluate the AI4I multi-label failure-mode models.

Protocol fixed before fitting:
- One independent binary model per mode. RNF has a single Train positive, so it gets no model.
- Candidates are compared by macro average precision on out-of-fold Train scores.
- Thresholds maximize F1 on the same out-of-fold scores. Validation never tunes anything.
- The served model averages the five fold members. Members on both sides of the
  threshold mean the prediction is reported as uncertain.
- The protected Test partition is not opened.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, f1_score, hamming_loss,
                             precision_recall_curve, precision_recall_fscore_support, roc_auc_score)
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.rag.ingest import sha256_file
from . import ai4i_data as data

SEED = 42
FOLDS = 5
MIN_POSITIVES = 20
MIN_VALIDATION_POSITIVES = 5
OUTPUT = data.ROOT / "data/processed/ai4i_modes_v1"


def estimator(kind):
    if kind == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
    if kind == "forest":
        return RandomForestClassifier(n_estimators=150, min_samples_leaf=2, random_state=SEED, n_jobs=1)
    return HistGradientBoostingClassifier(max_iter=100, max_leaf_nodes=15, min_samples_leaf=10,
                                          early_stopping=False, random_state=SEED)


CANDIDATES = {f"{kind}_{inputs}": (kind, inputs == "physical")
              for kind in ("logistic", "forest", "boosting") for inputs in ("raw", "physical")}


def best_threshold(target, score):
    precision, recall, cuts = precision_recall_curve(target, score)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    index = int(np.argmax(f1[:-1]))
    # The midpoint to the next lower score avoids a cut sitting on one observation.
    lower = score[score < cuts[index]]
    return float((cuts[index] + lower.max()) / 2) if len(lower) else float(cuts[index])


def interval(successes, total):
    """Wilson 95% interval, reported because positives are few."""
    if not total:
        return None
    z, p = 1.959964, successes / total
    centre = p + z * z / (2 * total)
    spread = z * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return [round(float((centre + sign * spread) / (1 + z * z / total)), 4) for sign in (-1, 1)]


def evaluate(target, score, predicted, threshold):
    precision, recall, f1, _ = precision_recall_fscore_support(
        target, predicted, average="binary", zero_division=0)
    tp = int((predicted & (target == 1)).sum())
    fp = int((predicted & (target == 0)).sum())
    fn = int((~predicted & (target == 1)).sum())
    return {
        "positives": int(target.sum()), "threshold": threshold,
        "precision": float(precision), "precision_95ci": interval(tp, tp + fp),
        "recall": float(recall), "recall_95ci": interval(tp, tp + fn), "f1": float(f1),
        "pr_auc": float(average_precision_score(target, score)),
        "roc_auc": float(roc_auc_score(target, score)),
        "brier": float(brier_score_loss(target, score)),
        "confusion": {"tn": int(len(target) - tp - fp - fn), "fp": fp, "fn": fn, "tp": tp},
    }


def cross_fit(kind, x, y):
    scores, members = np.empty(len(y)), []
    for fit, out in StratifiedKFold(FOLDS, shuffle=True, random_state=SEED).split(x, y):
        model = estimator(kind).fit(x[fit], y[fit])
        scores[out] = model.predict_proba(x[out])[:, 1]
        members.append(model)
    return scores, members


def train(output=OUTPUT):
    sets = data.load()
    train_set, held = sets["train"], sets["validation"]
    supported = [mode for i, mode in enumerate(data.MODES)
                 if train_set["labels"][:, i].sum() >= MIN_POSITIVES]
    jobs = [(name, mode) for name in CANDIDATES for mode in supported]
    inputs = {physical: data.features(train_set["type"], train_set["values"], physical=physical)
              for physical in (False, True)}
    fitted = joblib.Parallel(n_jobs=4, prefer="threads")(
        joblib.delayed(cross_fit)(CANDIDATES[name][0], inputs[CANDIDATES[name][1]],
                                  train_set["labels"][:, data.MODES.index(mode)]) for name, mode in jobs)
    oof = {job: result[0] for job, result in zip(jobs, fitted, strict=True)}
    members = {job: result[1] for job, result in zip(jobs, fitted, strict=True)}
    comparison = {}
    for name in CANDIDATES:
        ap = {mode: float(average_precision_score(
            train_set["labels"][:, data.MODES.index(mode)], oof[name, mode])) for mode in supported}
        comparison[name] = {"oof_pr_auc": ap, "macro_oof_pr_auc": float(np.mean(list(ap.values())))}
    selected = max(comparison, key=lambda name: comparison[name]["macro_oof_pr_auc"])
    physical = CANDIDATES[selected][1]
    x_held = data.features(held["type"], held["values"], physical=physical)

    thresholds, results, columns = {}, {}, []
    fold_scores = {}
    for mode in supported:
        i = data.MODES.index(mode)
        thresholds[mode] = best_threshold(train_set["labels"][:, i], oof[selected, mode])
        folds = np.stack([m.predict_proba(x_held)[:, 1] for m in members[selected, mode]])
        fold_scores[mode] = folds
        score = folds.mean(axis=0)
        predicted = score >= thresholds[mode]
        columns.append(predicted)
        above = (folds >= thresholds[mode]).sum(axis=0)
        results[mode] = evaluate(held["labels"][:, i], score, predicted, thresholds[mode]) | {
            "uncertain_rows": int(((above > 0) & (above < FOLDS)).sum()),
            "evaluation": "SUPPORTED" if held["labels"][:, i].sum() >= MIN_VALIDATION_POSITIVES
            else "UNSUPPORTED_TOO_FEW_POSITIVES"}
    predicted = np.column_stack(columns)
    truth = held["labels"][:, [data.MODES.index(mode) for mode in supported]]
    failed = truth.any(axis=1)

    # How much of the score is the benchmark's own label definition?
    audit = {}
    for split, block in sets.items():
        for mode, rule in data.published_rules(block["type"], block["values"]).items():
            y = block["labels"][:, data.MODES.index(mode)]
            audit.setdefault(mode, {})[split] = {
                "f1": float(f1_score(y, rule, zero_division=0)),
                "disagreements": int((rule != y).sum())}
    twf = train_set["values"][train_set["labels"][:, 0] == 1, 4]
    values = train_set["values"]
    joint = np.column_stack([values[:, 0], values[:, 1], np.log(values[:, 2]), values[:, 3], values[:, 4]])
    centre, precision = joint.mean(axis=0), np.linalg.inv(np.cov(joint.T))
    distance = np.einsum("ij,jk,ik->i", joint - centre, precision, joint - centre)
    gap = values[:, 1] - values[:, 0]

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = output / stamp
    folder.mkdir(parents=True)
    joblib.dump({mode: members[selected, mode] for mode in supported}, folder / "models.joblib", compress=3)
    report = {
        "schema": "ai4i-mode-package-v1", "run_id": stamp, "status": "INTERNAL_VALIDATION_ONLY",
        "model": selected, "physical_features": physical,
        "features": list(data.PHYSICAL_FEATURES if physical else data.RAW_FEATURES),
        "score_semantics": "UNCALIBRATED_MODEL_SCORE_NOT_PROBABILITY",
        "supported_modes": supported,
        "unsupported_modes": {mode: {
            "train_positives": int(train_set["labels"][:, i].sum()),
            "validation_positives": int(held["labels"][:, i].sum()),
            "reason": "Too few positive examples to train or evaluate a model."}
            for i, mode in enumerate(data.MODES) if mode not in supported},
        "thresholds": thresholds,
        "support": {
            "minimum": dict(zip(data.FIELDS, values.min(axis=0).tolist(), strict=True)),
            "maximum": dict(zip(data.FIELDS, values.max(axis=0).tolist(), strict=True)),
            "median": dict(zip(data.FIELDS, np.median(values, axis=0).tolist(), strict=True)),
            "temperature_gap_K": [float(gap.min()), float(gap.max())],
            "joint_centre": centre.tolist(), "joint_precision": precision.tolist(),
            "joint_distance_limit": float(distance.max()),
            "joint_basis": "Squared Mahalanobis distance, limit set at the Train maximum",
        },
        "candidate_comparison": comparison,
        "validation": {
            "rows": len(truth), "per_mode": results,
            "macro_f1": float(f1_score(truth, predicted, average="macro", zero_division=0)),
            "micro_f1": float(f1_score(truth, predicted, average="micro", zero_division=0)),
            "hamming_loss": float(hamming_loss(truth, predicted)),
            "exact_match_ratio": float((truth == predicted).all(axis=1).mean()),
            "exact_match_ratio_failed_rows": float((truth == predicted).all(axis=1)[failed].mean()),
            "all_negative_exact_match_baseline": float((~failed).mean()),
            "failed_rows": int(failed.sum()), "multi_mode_rows": int((truth.sum(axis=1) > 1).sum()),
            "multi_mode_rows_exact": int(((truth == predicted).all(axis=1) & (truth.sum(axis=1) > 1)).sum()),
        },
        "label_rule_audit": {
            "published_rules": audit,
            "twf_train_wear_range_min": [float(twf.min()), float(twf.max())],
            "interpretation": "HDF, PWF and OSF labels come from deterministic formulas over the same "
                              "inputs. High scores show recovery of those formulas, not industrial skill.",
        },
        "calibration": "NOT_CLAIMED. Validation holds 6 to 23 positives per mode, too few to support it.",
        "data": {
            "source": "AI4I 2020, Mendeley Data 10.17632/5ww3zv87y7.1 (publisher-synthetic benchmark)",
            "csv_sha256": data.RAW_SHA256,
            "splits": {name: {"rows": count, "membership_sha256": pin}
                       for name, (count, pin) in data.SPLITS.items()},
            "excluded_label_disagreements": 27,
            "protected_test_opened": False,
        },
        "protocol": {"folds": FOLDS, "seed": SEED, "selection": "macro out-of-fold PR-AUC on Train",
                     "threshold": "maximum out-of-fold F1 on Train"},
        "runtime": {"python": sys.version.split()[0], **{name: version(name) for name in
                                                          ("numpy", "scikit-learn", "joblib")}},
        "code_sha256": {name: sha256_file(Path(__file__).with_name(name))
                        for name in ("ai4i_data.py", "train_modes.py")},
        "models_sha256": sha256_file(folder / "models.joblib"),
    }
    (folder / "package.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return folder, report


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    path, summary = train()
    print(json.dumps({"package": str(path), "package_sha256": sha256_file(path / "package.json"),
                      "model": summary["model"], "candidates": {
                          k: v["macro_oof_pr_auc"] for k, v in summary["candidate_comparison"].items()},
                      "validation": summary["validation"],
                      "rules": summary["label_rule_audit"]}, indent=1))
