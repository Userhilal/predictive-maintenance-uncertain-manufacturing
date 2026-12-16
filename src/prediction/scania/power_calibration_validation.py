"""Paired out-of-fold validation of SCANIA power-sensitivity calibration.

This follow-up reuses the frozen base models and the existing validation
preprocessing contract. It does not retrain, open the official test partition,
modify source data, or serialize vehicle-level predictions.

The bootstrap is vectorized: one stratified set of vehicle resampling weights
is shared across all paired comparisons in a run. This preserves pairing and
avoids a Python loop over bootstrap replicates.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .interval_calibration import (
    CalibrationSupportError,
    _crossfit,
    _latest_directory,
    _latest_schema_audit,
    _load_training_models,
    _load_validation_landmarks,
    _predict_base_hazards,
    _preprocess_from_artifact,
    _read_header,
    _verify_schema_audit,
    _metrics,
)

ROOT = Path(__file__).resolve().parents[3]
EPS = np.finfo(np.float64).tiny
SURVIVOR_CLASSES = {
    "6": (0, 1, 2, 3),
    "12": (0, 1, 2),
    "24": (0, 1),
    "48": (0,),
}


def _stratified_bootstrap_weights(labels, replicates, seed):
    """Return integer bootstrap multiplicities with each class count preserved."""
    labels = np.asarray(labels, dtype=np.int64)
    if (
        labels.ndim != 1
        or len(labels) < 2
        or np.any(~np.isin(labels, np.arange(5)))
    ):
        raise ValueError("Bootstrap labels must be a non-empty vector of classes 0..4")
    if not isinstance(replicates, (int, np.integer)) or replicates < 100:
        raise ValueError("Use at least 100 stratified bootstrap replicates")

    rng = np.random.default_rng(seed)
    weights = np.zeros((int(replicates), len(labels)), dtype=np.int32)
    for label in range(5):
        indices = np.flatnonzero(labels == label)
        if len(indices) == 0:
            raise ValueError("Every interval class is required for stratified bootstrap")
        probabilities = np.full(len(indices), 1.0 / len(indices), dtype=np.float64)
        sampled_counts = rng.multinomial(
            len(indices), probabilities, size=int(replicates)
        )
        weights[:, indices] = sampled_counts.astype(np.int32, copy=False)

    if not np.all(weights.sum(axis=1) == len(labels)):
        raise RuntimeError("Stratified bootstrap weights do not preserve cohort size")
    return weights


def _validate_probabilities(labels, probabilities, name):
    values = np.asarray(probabilities, dtype=np.float64)
    if (
        values.shape != (len(labels), 5)
        or not np.isfinite(values).all()
        or np.any(values < 0.0)
        or np.any(values > 1.0)
        or not np.allclose(values.sum(axis=1), 1.0, rtol=0.0, atol=1e-8)
    ):
        raise ValueError(
            f"{name} probabilities must be finite (n, 5) rows summing to one"
        )
    return values


def _row_metric_components(labels, probabilities):
    """Compute per-vehicle losses and event probabilities for vectorized bootstrap."""
    rows = np.arange(len(labels))
    observed_one_hot = np.eye(5, dtype=np.float64)[labels]
    components = {
        "interval_negative_log_likelihood": -np.log(
            np.maximum(probabilities[rows, labels], EPS)
        ),
        "multiclass_brier_score": np.sum(
            (probabilities - observed_one_hot) ** 2, axis=1
        ),
        "horizons": {},
    }
    for index, horizon in enumerate(("6", "12", "24", "48")):
        observed_event = (labels >= (4 - index)).astype(np.float64)
        predicted_event = np.clip(
            1.0 - probabilities[:, SURVIVOR_CLASSES[horizon]].sum(axis=1),
            0.0,
            1.0,
        )
        binary_brier = (predicted_event - observed_event) ** 2
        binary_log_loss = -(
            observed_event * np.log(np.maximum(predicted_event, EPS))
            + (1.0 - observed_event)
            * np.log(np.maximum(1.0 - predicted_event, EPS))
        )
        components["horizons"][horizon] = {
            "observed_event_rate": float(observed_event.mean()),
            "predicted_event": predicted_event,
            "binary_brier": binary_brier,
            "binary_log_loss": binary_log_loss,
        }
    return components


def _summary(point_estimate, bootstrap_values, replicates):
    return {
        "point_estimate_left_minus_right": float(point_estimate),
        "percentile_95_ci": [
            float(np.quantile(bootstrap_values, 0.025)),
            float(np.quantile(bootstrap_values, 0.975)),
        ],
        "bootstrap_fraction_delta_below_zero": float(
            np.mean(bootstrap_values < 0.0)
        ),
        "replicates": int(replicates),
    }


def _paired_stratified_prediction_bootstrap(
    labels,
    left_probabilities,
    right_probabilities,
    *,
    left_name,
    right_name,
    bootstrap_weights,
):
    """Compare two OOF probability matrices on identical stratified resamples.

    A negative left-minus-right delta favours the left candidate because all
    reported metrics are losses or absolute event-rate gaps.
    """
    labels = np.asarray(labels, dtype=np.int64)
    if (
        labels.ndim != 1
        or len(labels) < 2
        or np.any(~np.isin(labels, np.arange(5)))
    ):
        raise ValueError("Comparison labels must be a non-empty vector of classes 0..4")

    left = _validate_probabilities(labels, left_probabilities, left_name)
    right = _validate_probabilities(labels, right_probabilities, right_name)
    weights = np.asarray(bootstrap_weights, dtype=np.int32)
    if (
        weights.ndim != 2
        or weights.shape[1] != len(labels)
        or weights.shape[0] < 100
        or np.any(weights < 0)
        or not np.all(weights.sum(axis=1) == len(labels))
    ):
        raise ValueError("Bootstrap weights must be valid (replicates, vehicles) counts")
    for label in range(5):
        expected_count = int(np.sum(labels == label))
        if expected_count == 0 or not np.all(
            weights[:, labels == label].sum(axis=1) == expected_count
        ):
            raise ValueError("Bootstrap weights must preserve every observed class count")

    n = len(labels)
    replicates = weights.shape[0]
    left_parts = _row_metric_components(labels, left)
    right_parts = _row_metric_components(labels, right)

    results = {}
    for metric in (
        "interval_negative_log_likelihood",
        "multiclass_brier_score",
    ):
        row_delta = left_parts[metric] - right_parts[metric]
        results[metric] = _summary(
            row_delta.mean(),
            (weights @ row_delta) / n,
            replicates,
        )

    horizon_results = {}
    for horizon in ("6", "12", "24", "48"):
        left_h = left_parts["horizons"][horizon]
        right_h = right_parts["horizons"][horizon]
        horizon_metrics = {}
        for metric in ("binary_brier", "binary_log_loss"):
            row_delta = left_h[metric] - right_h[metric]
            horizon_metrics[metric] = _summary(
                row_delta.mean(),
                (weights @ row_delta) / n,
                replicates,
            )

        observed_rate = left_h["observed_event_rate"]
        left_point_gap = abs(float(left_h["predicted_event"].mean()) - observed_rate)
        right_point_gap = abs(float(right_h["predicted_event"].mean()) - observed_rate)
        left_bootstrap_rate = (weights @ left_h["predicted_event"]) / n
        right_bootstrap_rate = (weights @ right_h["predicted_event"]) / n
        gap_delta = (
            np.abs(left_bootstrap_rate - observed_rate)
            - np.abs(right_bootstrap_rate - observed_rate)
        )
        horizon_metrics["absolute_event_rate_gap"] = _summary(
            left_point_gap - right_point_gap,
            gap_delta,
            replicates,
        )
        horizon_results[horizon] = horizon_metrics

    return {
        "status": "PAIRED_STRATIFIED_BOOTSTRAP_COMPLETED",
        "comparison": f"{left_name} minus {right_name}",
        "negative_delta_favours": f"{left_name} (lower loss or absolute calibration gap)",
        "positive_delta_favours": f"{right_name} (lower loss or absolute calibration gap)",
        "bootstrap_fraction_note": (
            "Descriptive fraction of bootstrap deltas below zero; not a p-value."
        ),
        "resampling": (
            "Paired vehicle-level bootstrap, stratified by observed interval class; "
            "identical resampling weights are used for both candidates and all "
            "comparisons in this run."
        ),
        "metrics": {
            "interval_negative_log_likelihood": results[
                "interval_negative_log_likelihood"
            ],
            "multiclass_brier_score": results["multiclass_brier_score"],
            "horizons": horizon_results,
        },
    }


def _fold_stability(fold_parameters):
    successful = []
    boundary_hit_folds = []
    for fold_result in fold_parameters:
        fitted = fold_result.get("power_sensitivity", {})
        if fitted.get("optimizer_success") is True:
            successful.append(fitted)
            if fitted.get("boundary_hit") is True:
                boundary_hit_folds.append(int(fold_result["fold"]))

    def describe(key):
        values = np.asarray([item[key] for item in successful], dtype=np.float64)
        if not len(values):
            return None
        return {
            "minimum": float(values.min()),
            "median": float(np.median(values)),
            "maximum": float(values.max()),
            "standard_deviation": float(values.std()),
        }

    return {
        "successful_folds": len(successful),
        "total_folds": len(fold_parameters),
        "boundary_hit_folds": boundary_hit_folds,
        "alpha": describe("alpha"),
        "beta": describe("beta"),
        "interpretation": (
            "Descriptive fold stability only; no automatic acceptance threshold "
            "is applied."
        ),
    }


def run(args):
    started = time.perf_counter()
    data_dir = Path(args.data_dir).expanduser().resolve()
    schema_path = (
        Path(args.schema_audit).expanduser().resolve()
        if args.schema_audit
        else _latest_schema_audit(Path(args.schema_audit_root).expanduser().resolve())
    )
    schema_report = _verify_schema_audit(schema_path, data_dir)

    run_dir = (
        Path(args.run_dir).expanduser().resolve()
        if args.run_dir
        else _latest_directory(
            Path(args.training_root).expanduser().resolve(),
            ("survival_report.json", "survival_parameters.npz"),
        )
    )
    audit_path = Path(args.audit).expanduser().resolve()
    manifest_path = Path(args.manifest).expanduser().resolve()
    training_report, params, artifact_audit = _load_training_models(
        run_dir, data_dir, audit_path, manifest_path
    )

    train_header = _read_header(data_dir / "train_operational_readouts.csv")
    vehicle_ids, raw_features, landmark_times, labels, sensor_names = (
        _load_validation_landmarks(data_dir, train_header)
    )
    if len(sensor_names) != 105:
        raise ValueError("Expected the original 105-sensor feature contract")
    expected_feature_names = (
        [f"sensor::{name}" for name in sensor_names]
        + ["current_age_time_step"]
        + [f"missing::{name}" for name in sensor_names]
    )
    if params["model_feature_names"].tolist() != expected_feature_names:
        raise ValueError("Validation sensor order differs from the saved model feature order")

    x, preprocessing_audit = _preprocess_from_artifact(
        raw_features, landmark_times, params
    )
    hazards = _predict_base_hazards(x, params)
    if args.folds < 2 or args.folds > int(np.min(np.bincount(labels))):
        raise ValueError("Fold count must be between 2 and the smallest class count")
    if args.bootstrap_replicates < 100:
        raise ValueError("Use at least 100 bootstrap replicates")

    # One deterministic resampling matrix is reused for every comparison.
    # This preserves paired sampling and avoids regenerating bootstrap draws.
    bootstrap_weights = _stratified_bootstrap_weights(
        labels, args.bootstrap_replicates, args.random_state + 31
    )

    model_results = {}
    oof_predictions = {}
    for model_name, model_hazards in hazards.items():
        try:
            outputs, fold_parameters, power_failures = _crossfit(
                model_hazards, labels, args.folds, args.random_state
            )
        except CalibrationSupportError as exc:
            model_results[model_name] = {
                "status": "BLOCKED_BASELINE_INTERVAL_SUPPORT",
                "reason": str(exc),
            }
            oof_predictions[model_name] = None
            continue

        intercept = outputs["intercept_only"]
        power = outputs["power_sensitivity"]
        model_result = {
            "status": "CROSS_FITTED",
            "intercept_only": {
                "metrics": _metrics(labels, intercept),
            },
            "fold_parameters": fold_parameters,
            "power_sensitivity_fold_stability": _fold_stability(fold_parameters),
            "power_failures": power_failures,
        }
        if power is None:
            model_result["power_sensitivity"] = {
                "status": "SENSITIVITY_FIT_FAILED",
                "reason": "At least one fold could not fit the positive-power calibrator.",
            }
            model_result["power_vs_intercept_only"] = {
                "status": "PAIRED_COMPARISON_BLOCKED"
            }
        else:
            model_result["power_sensitivity"] = {
                "status": "CROSS_FITTED_SENSITIVITY",
                "metrics": _metrics(labels, power),
            }
            model_result["power_vs_intercept_only"] = (
                _paired_stratified_prediction_bootstrap(
                    labels,
                    power,
                    intercept,
                    left_name="Power sensitivity",
                    right_name="Intercept-only calibration",
                    bootstrap_weights=bootstrap_weights,
                )
            )
        model_results[model_name] = model_result
        oof_predictions[model_name] = outputs

    cox = oof_predictions.get("cox_ph")
    aft = oof_predictions.get("weibull_aft")
    if (
        cox is not None
        and aft is not None
        and cox["power_sensitivity"] is not None
        and aft["power_sensitivity"] is not None
    ):
        cross_model_power = _paired_stratified_prediction_bootstrap(
            labels,
            cox["power_sensitivity"],
            aft["power_sensitivity"],
            left_name="Cox PH power sensitivity",
            right_name="Weibull AFT power sensitivity",
            bootstrap_weights=bootstrap_weights,
        )
    else:
        cross_model_power = {
            "status": "PAIRED_COMPARISON_BLOCKED",
            "reason": (
                "Both models must produce complete power-sensitivity OOF predictions."
            ),
        }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report = {
        "schema": "scania-power-calibration-validation-v1",
        "status": "POWER_CALIBRATION_PAIRED_VALIDATION_COMPLETED_PENDING_REVIEW",
        "created_utc": stamp,
        "validation_schema_audit": {
            "status": schema_report["status"],
            "source_sha256": schema_report["source_sha256"],
            "published_descriptor_counts_match": schema_report[
                "published_descriptor_counts_match"
            ],
        },
        "training_model": {
            "training_run_id": artifact_audit["training_run_id"],
            "training_report_sha256": artifact_audit["training_report_sha256"],
            "survival_parameters_sha256": artifact_audit[
                "survival_parameters_sha256"
            ],
            "verified_training_source_sha256": artifact_audit[
                "verified_training_source_sha256"
            ],
            "model_retrained": False,
            "preprocessing_audit": preprocessing_audit,
        },
        "cohort": {
            "vehicles": int(len(vehicle_ids)),
            "class_counts": {
                str(label): int(np.sum(labels == label)) for label in range(5)
            },
            "landmark": "maximum time_step readout per validation vehicle",
        },
        "validation_design": {
            "scheme": "StratifiedKFold at vehicle level; deterministic out-of-fold predictions",
            "folds": int(args.folds),
            "random_state": int(args.random_state),
            "bootstrap_replicates": int(args.bootstrap_replicates),
            "bootstrap_seed": int(args.random_state + 31),
            "bootstrap_scope": (
                "One common paired vehicle-level bootstrap matrix, stratified by "
                "observed interval class and reused across all comparisons; conditional "
                "on class counts and fixed OOF predictions."
            ),
            "base_model_parameters_frozen": True,
            "official_test_opened": False,
            "source_rows_modified": False,
            "synthetic_data_created": False,
            "vehicle_level_predictions_serialized": False,
        },
        "models": model_results,
        "cross_model_power_sensitivity": cross_model_power,
        "interpretation": (
            "A negative left-minus-right delta favours the left candidate because "
            "all reported quantities are losses or absolute event-rate gaps. Review "
            "point estimates, paired percentile intervals, fold stability and rare "
            "class counts together. Bootstrap fractions are descriptive, not p-values. "
            "No automatic winner or calibration acceptance is declared."
        ),
        "limitations": [
            "Bootstrap intervals are conditional on fixed out-of-fold predictions and observed class counts.",
            "Intervals do not include base-model refitting, fold-assignment uncertainty, or class-prevalence uncertainty.",
            "Classes 1 and 2 are rare; power-sensitivity fold parameters remain exploratory.",
            "The validation landmark-selection shift remains present.",
            "Only the published 6, 12, 24 and 48 anonymized time-step boundaries are evaluated.",
            "No official test file is opened and no test metric is computed.",
            "No physical RUL, exact failure-time, arbitrary-horizon, or industrial-readiness claim is made.",
        ],
        "runtime_seconds": round(time.perf_counter() - started, 3),
    }

    output_root = Path(args.output_root).expanduser().resolve()
    try:
        relative = output_root.relative_to(ROOT)
        subprocess.run(
            ["git", "check-ignore", "-q", "--", relative.as_posix()],
            cwd=ROOT,
            check=True,
        )
    except (subprocess.CalledProcessError, ValueError) as exc:
        raise SystemExit(
            "Output root must be inside a Git-ignored path such as data/processed/"
        ) from exc

    output_dir = output_root / stamp
    output_dir.mkdir(parents=True, exist_ok=False)
    report_path = output_dir / "power_calibration_validation_report.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print("POWER_CALIBRATION_VALIDATION_REPORT", report_path, flush=True)
    print(json.dumps(report, indent=2), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Paired OOF validation of SCANIA power-sensitivity calibration"
    )
    parser.add_argument(
        "--data-dir",
        default=str(Path.home() / "Documents" / "2024-34-2" / "data"),
    )
    parser.add_argument("--schema-audit", default=None)
    parser.add_argument(
        "--schema-audit-root",
        default=str(ROOT / "data/processed/scania_validation_schema_audit_v1"),
    )
    parser.add_argument(
        "--training-root",
        default=str(ROOT / "data/processed/scania_rul_v1"),
    )
    parser.add_argument("--run-dir", default=None)
    parser.add_argument(
        "--audit",
        default=str(ROOT / "data/processed/scania_audit.json"),
    )
    parser.add_argument(
        "--manifest",
        default=str(
            ROOT
            / "data/processed/scania_training_manifest/train_original_observation_manifest.csv"
        ),
    )
    parser.add_argument(
        "--output-root",
        default=str(ROOT / "data/processed/scania_power_calibration_validation_v1"),
    )
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--bootstrap-replicates", type=int, default=1000)
    parser.add_argument("--random-state", type=int, default=20261216)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
