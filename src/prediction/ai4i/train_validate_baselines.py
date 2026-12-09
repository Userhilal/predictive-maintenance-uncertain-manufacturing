"""Step 5.1.2 — explicit, Train-only fitting and Validation-only scoring.

Runs solely with validated local Stage 5/6 AI4I files. The legacy Step 5.1.1
policy and baseline configuration remain immutable. No Test file is opened,
no new split or preprocessing is performed, and no model is serialized.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score, balanced_accuracy_score, brier_score_loss,
    confusion_matrix, f1_score, fbeta_score, matthews_corrcoef,
    precision_score, recall_score, roc_auc_score,
)

from .access_policy import load_access_policy, require_partition_access
from .baseline_config import build_baseline_estimators, load_baseline_config
from .data_loader import load_development_data
from .evaluation_protocol import load_evaluation_protocol
from .feature_contract import FEATURE_COLUMNS, PROJECT_ROOT, sha256_file

MODEL_ORDER = ("dummy_classifier", "logistic_regression", "random_forest")
OUTPUT_DIR = PROJECT_ROOT / "reports" / "ai4i" / "step512_local"
THRESHOLDS = tuple(round(value / 100, 2) for value in range(5, 100, 5))


class Step512Error(RuntimeError):
    """An unauthorized or invalid Train/Validation baseline experiment."""


def require_step512_authorization(approved: bool) -> None:
    """Never invoke fit/predict unless the owner explicitly opts in."""
    if approved is not True:
        raise Step512Error(
            "Step 5.1.2 is not executed by default. "
            "Run with --authorize-step512 only after supervisor permission."
        )


def validate_preconditions() -> None:
    """Fail closed if any historical partition or estimator policy changes."""
    policy = load_access_policy()
    config = load_baseline_config()
    protocol = load_evaluation_protocol()
    if policy["protected_partition"] != "test":
        raise Step512Error("The protected Test partition must remain locked.")
    if policy["development_partitions"] != ["train", "validation"]:
        raise Step512Error("Only Train and Validation may be used.")
    if config["model_order"] != list(MODEL_ORDER):
        raise Step512Error("Unapproved baseline model selection.")
    if protocol["primary_metric"] != "average_precision":
        raise Step512Error("Average Precision must remain the primary metric.")
    if protocol["data_access"]["model_selection_on"] != ["validation"]:
        raise Step512Error("Model selection must use Validation only.")
    if protocol["data_access"]["protected_test_used_during_development"]:
        raise Step512Error("Test leakage policy violation.")
    require_partition_access("train", "development_loading")
    require_partition_access("validation", "development_loading")


def _binary_metrics(y: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise Step512Error("Invalid failure probability output.")
    predictions = (scores >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, predictions, labels=[0, 1]).ravel()
    result = {
        "threshold": float(threshold),
        "average_precision": float(average_precision_score(y, scores)),
        "precision": float(precision_score(y, predictions, zero_division=0)),
        "recall": float(recall_score(y, predictions, zero_division=0)),
        "f1": float(f1_score(y, predictions, zero_division=0)),
        "f2": float(fbeta_score(y, predictions, beta=2, zero_division=0)),
        "roc_auc": float(roc_auc_score(y, scores)),
        "balanced_accuracy": float(balanced_accuracy_score(y, predictions)),
        "mcc": float(matthews_corrcoef(y, predictions)),
        "brier_score": float(brier_score_loss(y, scores)),
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_positives": int(tp),
        "true_negatives": int(tn),
    }
    return result


def choose_validation_threshold(y: np.ndarray, scores: np.ndarray) -> dict:
    """Predeclared F2-oriented operating point, not a monetary optimum.

    The threshold is exploratory. Ties prefer higher precision, then a
    higher threshold to reduce the alert burden.
    """
    candidates = [_binary_metrics(y, scores, threshold) for threshold in THRESHOLDS]
    best = max(candidates, key=lambda row: (
        row["f2"], row["precision"], row["threshold"]
    ))
    return {
        "selection_method": "validation F2; tie: precision, then higher threshold",
        "business_costs_estimated": False,
        "candidates": [
            {"threshold": row["threshold"], "precision": row["precision"],
             "recall": row["recall"], "f2": row["f2"],
             "false_positives": row["false_positives"],
             "false_negatives": row["false_negatives"]}
            for row in candidates
        ],
        "chosen_threshold": best["threshold"],
        "selection_status": "EXPLORATORY_VALIDATION_ONLY_NOT_TEST_LOCKED",
    }


def _calibration_diagnostic(y: np.ndarray, scores: np.ndarray) -> dict:
    # Descriptive only; no calibration model is fitted.
    actual, predicted = calibration_curve(y, scores, n_bins=5, strategy="quantile")
    return {
        "method": "quantile_bins",
        "requested_bins": 5,
        "observed_fraction_positive": [float(v) for v in actual],
        "mean_predicted_probability": [float(v) for v in predicted],
        "limitation": "Validation contains only 50 failures; no calibrated-probability claim.",
        "calibrator_fitted": False,
    }


def run_step512(authorized: bool = False, output_dir: Path = OUTPUT_DIR) -> dict:
    require_step512_authorization(authorized)
    validate_preconditions()
    data = load_development_data()
    if list(data.train.X.columns) != list(FEATURE_COLUMNS):
        raise Step512Error("Train feature schema changed.")
    if list(data.validation.X.columns) != list(FEATURE_COLUMNS):
        raise Step512Error("Validation feature schema changed.")
    if set(data.train.udi) & set(data.validation.udi):
        raise Step512Error("Train/Validation UDI overlap.")

    train_y = data.train.y.to_numpy(dtype=int)
    validation_y = data.validation.y.to_numpy(dtype=int)
    if np.unique(train_y).tolist() != [0, 1] or np.unique(validation_y).tolist() != [0, 1]:
        raise Step512Error("Binary target domain invalid.")
    estimators = build_baseline_estimators()  # validated, unfitted
    results: dict[str, dict] = {}
    frames: list[pd.DataFrame] = []
    for name in MODEL_ORDER:
        estimator = estimators[name]
        estimator.fit(data.train.X, data.train.y)  # Train ONLY
        probabilities = estimator.predict_proba(data.validation.X)
        classes = list(estimator.classes_)
        if classes != [0, 1] or probabilities.shape != (len(validation_y), 2):
            raise Step512Error(f"{name}: invalid probability interface.")
        scores = probabilities[:, classes.index(1)]
        reference = _binary_metrics(validation_y, scores, 0.5)
        threshold = choose_validation_threshold(validation_y, scores)
        chosen = _binary_metrics(validation_y, scores, threshold["chosen_threshold"])
        results[name] = {
            "model": name,
            "primary_metric": "average_precision",
            "at_reference_threshold_0_5": reference,
            "at_selected_validation_threshold": chosen,
            "threshold_selection": threshold,
            "calibration_diagnostic": _calibration_diagnostic(validation_y, scores),
            "estimator_parameters": estimator.get_params(deep=False),
            "trained_on": "train",
            "evaluated_on": "validation",
        }
        frames.append(pd.DataFrame({
            "source_udi": data.validation.udi.to_numpy(),
            "actual_failure": validation_y,
            "model_name": name,
            "probability_failure": scores,
            "prediction_0_5": (scores >= 0.5).astype(int),
            "prediction_selected": (scores >= threshold["chosen_threshold"]).astype(int),
            "selected_threshold": threshold["chosen_threshold"],
        }))

    # Choose model by ranking-only AP, not by Test or threshold-sensitive metrics.
    ranked = sorted(MODEL_ORDER, key=lambda name: (
        -results[name]["at_reference_threshold_0_5"]["average_precision"],
        MODEL_ORDER.index(name),
    ))
    winner = ranked[0]
    output_dir = Path(output_dir).resolve()
    if output_dir != OUTPUT_DIR.resolve():
        raise Step512Error("Output directory must be the dedicated local Step 5.1.2 folder.")
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "status": "STEP512_LOCAL_TRAIN_VALIDATION_RESULTS",
        "project_step": "5.1.2",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_dataset": "AI4I 2020 (publisher-synthetic)",
        "data": data.summary(),
        "feature_names": list(FEATURE_COLUMNS),
        "model_order": list(MODEL_ORDER),
        "ranked_by_average_precision": ranked,
        "best_validation_average_precision_model": winner,
        "selection_rule": "maximum validation average precision; tied -> baseline model order",
        "model_results": results,
        "original_baseline_config_sha256": sha256_file(PROJECT_ROOT / "configs" / "ai4i_baseline_models.json"),
        "test_partition_loaded": False,
        "test_partition_scored": False,
        "test_release_authorized": False,
        "trained_models_serialized": False,
        "new_preprocessing_or_resampling": False,
        "limitations": [
            "Validation-only selection is optimistic; protected Test is not released.",
            "Threshold F2 criterion is exploratory, not an industrial cost optimum.",
            "Calibration curves are descriptive; no calibration model was fitted.",
            "AI4I is a publisher-synthetic benchmark, not real-world predictive proof.",
        ],
    }
    (output_dir / "validation_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8",
    )
    pd.concat(frames, ignore_index=True).to_csv(
        output_dir / "validation_predictions.csv", index=False
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--authorize-step512", action="store_true",
        help="Explicitly acknowledge supervisor approval for Step 5.1.2 training",
    )
    args = parser.parse_args()
    if not args.authorize_step512:
        parser.error(
            "Training disabled by default. Requires --authorize-step512 "
            "after supervisor permission."
        )
    report = run_step512(authorized=True)
    print(json.dumps({
        "status": report["status"],
        "train_rows": report["data"]["train"]["row_count"],
        "validation_rows": report["data"]["validation"]["row_count"],
        "ranked_by_average_precision": report["ranked_by_average_precision"],
        "validation_ap": {
            name: report["model_results"][name]["at_reference_threshold_0_5"]["average_precision"]
            for name in MODEL_ORDER
        },
        "output_dir": str(OUTPUT_DIR),
        "test_partition_loaded": False,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
