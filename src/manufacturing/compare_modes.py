"""Describe the AI4I failure categories and compare predefined CPU models on Train folds.

Rules written before the comparison was run:
- Candidates are listed in CANDIDATES. No other setting is tried.
- Every candidate is scored out-of-fold on Train only. Validation is not read by the comparison.
- The served recipe is replaced only if the best candidate's macro PR-AUC gain has a paired
  bootstrap 95% interval above zero. Otherwise the served package stays unchanged.
- The protected Test partition is never opened. Its size is quoted from the Stage 5 report.
"""
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.base import clone
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedKFold

from src import registry

from . import ai4i_data as data
from .train_modes import FOLDS, MIN_POSITIVES, SEED, best_threshold, estimator

SERVED = "forest_physical"
REPLICATES = 500
OUTPUT = data.ROOT / "docs/modeling/ai4i_modes_summary.json"
STAGE5 = data.ROOT / "data/processed/stage5_eligible_splits/stage5_split_report.json"


def model(kind, balanced):
    if kind == "extra_trees":
        built = ExtraTreesClassifier(n_estimators=150, min_samples_leaf=2, random_state=SEED, n_jobs=1)
    else:
        built = clone(estimator(kind))
    if balanced:
        built.set_params(**{"logisticregression__class_weight" if kind == "logistic"
                            else "class_weight": "balanced"})
    return built


CANDIDATES = {f"{kind}{'_balanced' if balanced else ''}_{inputs}": (kind, balanced, inputs == "physical")
              for kind in ("logistic", "forest", "extra_trees", "boosting")
              for balanced in (False, True) for inputs in ("raw", "physical")}


def out_of_fold(kind, balanced, x, y):
    scores = np.empty(len(y))
    for fit, out in StratifiedKFold(FOLDS, shuffle=True, random_state=SEED).split(x, y):
        scores[out] = model(kind, balanced).fit(x[fit], y[fit]).predict_proba(x[out])[:, 1]
    return scores


def f1(target, predicted):
    hits = int((predicted & (target == 1)).sum())
    return 2 * hits / max(1, int(predicted.sum() + target.sum()))


def describe(block):
    """Counts and distributions for one development partition."""
    labels, values = block["labels"], block["values"]
    count = labels.sum(axis=1)
    quantiles = (0, 0.05, 0.25, 0.5, 0.75, 0.95, 1)

    def spread(rows):
        return {field: [round(float(v), 3) for v in np.quantile(rows[:, i], quantiles)]
                for i, field in enumerate(data.FIELDS)}

    return {
        "rows": len(labels),
        "per_category": {mode: {
            "positive": int(labels[:, i].sum()), "negative": int((labels[:, i] == 0).sum()),
            "positive_rate": round(float(labels[:, i].mean()), 6),
            "negatives_per_positive": (round(float((labels[:, i] == 0).sum() / labels[:, i].sum()), 1)
                                       if labels[:, i].any() else None),
            "readings_when_positive": spread(values[labels[:, i] == 1]) if labels[:, i].any() else None,
        } for i, mode in enumerate(data.MODES)},
        "co_occurrence": {"order": list(data.MODES), "matrix": (labels.T @ labels).tolist()},
        "labels_per_row": {str(n): int((count == n).sum()) for n in range(int(count.max()) + 1)},
        "product_type": {kind: int((block["type"] == kind).sum()) for kind in data.TYPES},
        "readings": spread(values), "quantiles": list(quantiles),
        "missing_values": int(np.isnan(values).sum()),
        "duplicate_identifiers": int(len(block["udi"]) - len(np.unique(block["udi"]))),
    }


def run():
    sets = data.load()
    train = sets["train"]
    supported = [i for i in range(len(data.MODES)) if train["labels"][:, i].sum() >= MIN_POSITIVES]
    inputs = {physical: data.features(train["type"], train["values"], physical=physical)
              for physical in (False, True)}
    jobs = [(name, i) for name in CANDIDATES for i in supported]
    fitted = joblib.Parallel(n_jobs=6)(
        joblib.delayed(out_of_fold)(*CANDIDATES[name][:2], inputs[CANDIDATES[name][2]],
                                    train["labels"][:, i]) for name, i in jobs)
    scores = dict(zip(jobs, fitted, strict=True))
    rules = data.published_rules(train["type"], train["values"])

    comparison = {}
    for name in CANDIDATES:
        ap, best_f1 = {}, {}
        for i in supported:
            y, score = train["labels"][:, i], scores[name, i]
            ap[data.MODES[i]] = round(float(average_precision_score(y, score)), 4)
            best_f1[data.MODES[i]] = round(f1(y, score >= best_threshold(y, score)), 4)
        comparison[name] = {"oof_pr_auc": ap, "oof_f1_at_own_threshold": best_f1,
                            "macro_oof_pr_auc": round(float(np.mean(list(ap.values()))), 4)}
    best = max(comparison, key=lambda name: comparison[name]["macro_oof_pr_auc"])

    rng, gains = np.random.default_rng(SEED), []
    if best != SERVED:
        while len(gains) < REPLICATES:
            rows = rng.integers(0, len(train["labels"]), len(train["labels"]))
            truth = train["labels"][rows]
            if any(not truth[:, i].any() for i in supported):
                continue
            gains.append(np.mean([average_precision_score(truth[:, i], scores[best, i][rows])
                                  - average_precision_score(truth[:, i], scores[SERVED, i][rows])
                                  for i in supported]))
    interval = [round(float(v), 4) for v in np.quantile(gains, (0.025, 0.975))] if gains else None
    counts = json.loads(STAGE5.read_text(encoding="utf-8"))
    report = {
        "schema": "ai4i-category-summary-v1",
        "source": {"name": "AI4I 2020 (publisher-synthetic benchmark)",
                   "doi": "10.17632/5ww3zv87y7.1", "csv_sha256": data.RAW_SHA256,
                   "memberships": {name: {"rows": rows, "sha256": pin}
                                   for name, (rows, pin) in data.SPLITS.items()}},
        "eligibility": {"source_rows": 10000, "excluded_label_disagreements": 27, "eligible_rows": 9973,
                        "protected_test_rows": 9973 - sum(rows for rows, _ in data.SPLITS.values()),
                        "protected_test_opened": False,
                        "stage5_status": counts["status"]},
        "development": {name: describe(block) for name, block in sets.items()},
        "comparison": {
            "protocol": {"folds": FOLDS, "seed": SEED, "partition": "train",
                         "selection": "macro out-of-fold PR-AUC", "bootstrap_replicates": REPLICATES,
                         "replacement_rule": "95% paired bootstrap interval of the gain above zero"},
            "candidates": comparison,
            "published_rules_f1": {mode: round(f1(train["labels"][:, data.MODES.index(mode)], rule), 4)
                                   for mode, rule in rules.items()},
            "all_negative_f1": 0.0,
            "served": SERVED, "served_package_sha256": registry.entry("ai4i_modes")[1], "best": best, "gain_95ci": interval,
            "decision": "REPLACE" if interval and interval[0] > 0 else "KEEP_SERVED_PACKAGE",
        },
    }
    OUTPUT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    summary = run()
    for name, row in sorted(summary["comparison"]["candidates"].items(),
                            key=lambda item: -item[1]["macro_oof_pr_auc"]):
        print(f"{name:32} {row['macro_oof_pr_auc']:.4f} {row['oof_pr_auc']}")
    print({k: v for k, v in summary["comparison"].items() if k not in ("candidates", "protocol")})
    for name, block in summary["development"].items():
        print(name, block["labels_per_row"], block["co_occurrence"]["matrix"], block["missing_values"],
              {m: v["positive"] for m, v in block["per_category"].items()})
