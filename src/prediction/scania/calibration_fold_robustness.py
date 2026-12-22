"""Repeated cross-fit robustness audit for SCANIA interval calibration.

This audit evaluates sensitivity to the random fold assignment while keeping
the fitted Cox PH and Weibull AFT base models frozen. It writes aggregate
metrics and fold summaries only; OOF vehicle-level predictions stay in memory.
It never opens the official test partition or modifies source data.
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
    _metrics,
    _predict_base_hazards,
    _preprocess_from_artifact,
    _read_header,
    _verify_schema_audit,
)

ROOT = Path(__file__).resolve().parents[3]
HORIZONS = ("6", "12", "24", "48")
BASE_METRICS = ("interval_negative_log_likelihood", "multiclass_brier_score")
HORIZON_METRICS = ("binary_brier", "binary_log_loss", "absolute_event_rate_gap")


def _summary(values):
    """Summarize variation across repeats without treating repeats as p-values."""
    array = np.asarray(values, dtype=np.float64)
    if array.ndim != 1 or len(array) == 0 or not np.isfinite(array).all():
        raise ValueError("Summary values must be a non-empty finite vector")
    return {
        "count": int(len(array)),
        "mean": float(array.mean()),
        "median": float(np.median(array)),
        "minimum": float(array.min()),
        "maximum": float(array.max()),
        "standard_deviation": float(array.std()),
        "negative_count": int(np.sum(array < 0.0)),
        "positive_count": int(np.sum(array > 0.0)),
        "zero_count": int(np.sum(array == 0.0)),
    }


def _metric_set(metrics):
    """Keep the scalar metrics needed for repeat-level comparisons."""
    horizons = {}
    for horizon in HORIZONS:
        item = metrics["horizon_diagnostics"][horizon]
        horizons[horizon] = {
            "binary_brier": float(item["binary_brier"]),
            "binary_log_loss": float(item["binary_log_loss"]),
            "absolute_event_rate_gap": abs(
                float(item["event_rate_gap_predicted_minus_observed"])
            ),
        }
    return {
        "interval_negative_log_likelihood": float(
            metrics["interval_negative_log_likelihood"]
        ),
        "multiclass_brier_score": float(metrics["multiclass_brier_score"]),
        "horizons": horizons,
    }


def _difference(left, right):
    """Return left-minus-right deltas for losses and absolute calibration gaps."""
    result = {
        metric: float(left[metric] - right[metric])
        for metric in BASE_METRICS
    }
    result["horizons"] = {
        horizon: {
            metric: float(
                left["horizons"][horizon][metric]
                - right["horizons"][horizon][metric]
            )
            for metric in HORIZON_METRICS
        }
        for horizon in HORIZONS
    }
    return result


def _summarize_metric_sets(metric_sets):
    if not metric_sets:
        return {"status": "UNAVAILABLE_NO_COMPLETE_REPEATS"}
    return {
        "status": "SUMMARIZED_ACROSS_REPEATS",
        **{
            metric: _summary([item[metric] for item in metric_sets])
            for metric in BASE_METRICS
        },
        "horizons": {
            horizon: {
                metric: _summary(
                    [item["horizons"][horizon][metric] for item in metric_sets]
                )
                for metric in HORIZON_METRICS
            }
            for horizon in HORIZONS
        },
    }


def _fold_stability(repeat_records):
    successful = []
    boundary_hits = []
    failures = []
    total = 0
    for repeat_record in repeat_records:
        for fold_result in repeat_record.get("fold_parameters", []):
            total += 1
            fitted = fold_result.get("power_sensitivity", {})
            repeat_number = int(repeat_record["repeat"])
            fold_number = int(fold_result["fold"])
            if fitted.get("optimizer_success") is True:
                successful.append(fitted)
                if fitted.get("boundary_hit") is True:
                    boundary_hits.append(
                        {"repeat": repeat_number, "fold": fold_number}
                    )
            else:
                failures.append(
                    {
                        "repeat": repeat_number,
                        "fold": fold_number,
                        "reason": fitted.get("error", fitted.get("status", "unknown")),
                    }
                )

    def describe(key):
        values = np.asarray(
            [item[key] for item in successful if key in item],
            dtype=np.float64,
        )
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
        "total_folds": total,
        "boundary_hit_folds": boundary_hits,
        "failed_folds": failures,
        "alpha": describe("alpha"),
        "beta": describe("beta"),
        "interpretation": (
            "Descriptive stability across repeated fold assignments; no automatic "
            "calibration acceptance threshold is applied."
        ),
    }


def _validate_inputs(labels, folds, repeats):
    labels = np.asarray(labels, dtype=np.int64)
    if labels.ndim != 1 or len(labels) < 2 or np.any(~np.isin(labels, np.arange(5))):
        raise ValueError("Labels must be a non-empty vector of interval classes 0..4")
    counts = np.bincount(labels, minlength=5)
    if np.any(counts == 0):
        raise ValueError("All five interval classes are required")
    if not isinstance(folds, int) or folds < 2 or folds > int(counts.min()):
        raise ValueError("Fold count must be between 2 and the smallest class count")
    if not isinstance(repeats, int) or repeats < 2 or repeats > 20:
        raise ValueError("Use between 2 and 20 repeated cross-fit assignments")
    return counts


def run(args):
    started = time.perf_counter()
    data_dir = Path(args.data_dir).expanduser().resolve()
    schema_path = (
        Path(args.schema_audit).expanduser().resolve()
        if args.schema_audit
        else _latest_schema_audit(
            Path(args.schema_audit_root).expanduser().resolve()
        )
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

    class_counts = _validate_inputs(labels, args.folds, args.repeats)
    x, preprocessing_audit = _preprocess_from_artifact(
        raw_features, landmark_times, params
    )
    hazards_by_model = _predict_base_hazards(x, params)

    model_records = {"cox_ph": [], "weibull_aft": []}
    cross_model_records = []
    repeat_seeds = []
    for repeat_index in range(args.repeats):
        repeat_number = repeat_index + 1
        seed = int(args.random_state + repeat_index)
        repeat_seeds.append(seed)
        predictions = {}

        for model_name, hazards in hazards_by_model.items():
            try:
                outputs, fold_parameters, power_failures = _crossfit(
                    hazards, labels, args.folds, seed
                )
            except CalibrationSupportError as exc:
                model_records[model_name].append(
                    {
                        "repeat": repeat_number,
                        "seed": seed,
                        "status": "BLOCKED_BASELINE_INTERVAL_SUPPORT",
                        "reason": str(exc),
                    }
                )
                predictions[model_name] = None
                continue

            intercept_metrics = _metric_set(
                _metrics(labels, outputs["intercept_only"])
            )
            power_predictions = outputs["power_sensitivity"]
            record = {
                "repeat": repeat_number,
                "seed": seed,
                "status": "CROSS_FITTED",
                "intercept_only_metrics": intercept_metrics,
                "fold_parameters": fold_parameters,
                "power_failures": power_failures,
            }
            if power_predictions is None:
                record["power_sensitivity_status"] = "SENSITIVITY_FIT_FAILED"
                predictions[model_name] = None
            else:
                power_metrics = _metric_set(_metrics(labels, power_predictions))
                record["power_sensitivity_status"] = "CROSS_FITTED_SENSITIVITY"
                record["power_sensitivity_metrics"] = power_metrics
                record["power_minus_intercept_only_delta"] = _difference(
                    power_metrics, intercept_metrics
                )
                predictions[model_name] = power_metrics
            model_records[model_name].append(record)

        cox = predictions.get("cox_ph")
        aft = predictions.get("weibull_aft")
        if cox is not None and aft is not None:
            cross_model_records.append(
                {
                    "repeat": repeat_number,
                    "seed": seed,
                    "status": "COMPLETED",
                    "cox_minus_weibull_delta": _difference(cox, aft),
                }
            )
        else:
            cross_model_records.append(
                {
                    "repeat": repeat_number,
                    "seed": seed,
                    "status": "BLOCKED_INCOMPLETE_POWER_OOF_PREDICTIONS",
                }
            )

    models_report = {}
    for model_name, records in model_records.items():
        intercept_sets = [
            item["intercept_only_metrics"]
            for item in records
            if item.get("status") == "CROSS_FITTED"
        ]
        power_sets = [
            item["power_sensitivity_metrics"]
            for item in records
            if item.get("power_sensitivity_status") == "CROSS_FITTED_SENSITIVITY"
        ]
        delta_sets = [
            item["power_minus_intercept_only_delta"]
            for item in records
            if "power_minus_intercept_only_delta" in item
        ]
        completed = sum(item.get("status") == "CROSS_FITTED" for item in records)
        models_report[model_name] = {
            "status": (
                "REPEATED_CROSSFIT_COMPLETED"
                if completed == args.repeats and len(power_sets) == args.repeats
                else "REPEATED_CROSSFIT_PARTIAL"
            ),
            "repeats_requested": int(args.repeats),
            "repeats_with_intercept_oof": int(len(intercept_sets)),
            "repeats_with_power_oof": int(len(power_sets)),
            "intercept_only_metric_summary": _summarize_metric_sets(intercept_sets),
            "power_sensitivity_metric_summary": _summarize_metric_sets(power_sets),
            "power_minus_intercept_only_delta_summary": _summarize_metric_sets(
                delta_sets
            ),
            "power_fold_stability": _fold_stability(records),
            "repeats": records,
        }

    complete_cross = [
        item["cox_minus_weibull_delta"]
        for item in cross_model_records
        if item.get("status") == "COMPLETED"
    ]
    all_repeats_complete = (
        all(
            models_report[name]["status"] == "REPEATED_CROSSFIT_COMPLETED"
            for name in ("cox_ph", "weibull_aft")
        )
        and len(complete_cross) == args.repeats
    )
    report = {
        "schema": "scania-calibration-fold-robustness-v1",
        "status": (
            "REPEATED_CROSSFIT_ROBUSTNESS_COMPLETED_PENDING_REVIEW"
            if all_repeats_complete
            else "REPEATED_CROSSFIT_ROBUSTNESS_PARTIAL_PENDING_REVIEW"
        ),
        "created_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"),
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
                str(label): int(class_counts[label]) for label in range(5)
            },
            "landmark": "maximum supplied time_step readout per validation vehicle",
        },
        "validation_design": {
            "scheme": (
                "Repeated StratifiedKFold at vehicle level; each repeat produces "
                "one complete out-of-fold prediction per vehicle."
            ),
            "folds_per_repeat": int(args.folds),
            "repeats": int(args.repeats),
            "random_state_start": int(args.random_state),
            "repeat_seeds": repeat_seeds,
            "base_model_parameters_frozen": True,
            "official_test_opened": False,
            "source_rows_modified": False,
            "synthetic_data_created": False,
            "vehicle_level_predictions_serialized": False,
        },
        "models": models_report,
        "cross_model_power_sensitivity": {
            "status": (
                "REPEATED_COMPARISON_COMPLETED"
                if len(complete_cross) == args.repeats
                else "REPEATED_COMPARISON_PARTIAL"
            ),
            "comparison": "Cox PH power sensitivity minus Weibull AFT power sensitivity",
            "positive_delta_favours": "Weibull AFT (lower loss or absolute calibration gap)",
            "repeats_completed": int(len(complete_cross)),
            "delta_summary_across_repeats": _summarize_metric_sets(complete_cross),
            "repeats": cross_model_records,
        },
        "interpretation": (
            "Across-repeat summaries describe sensitivity to deterministic fold "
            "assignments. They are not confidence intervals or p-values. Negative "
            "power-minus-intercept deltas favour power sensitivity. Positive "
            "Cox-minus-Weibull deltas favour Weibull AFT."
        ),
        "limitations": [
            "Repeated cross-fitting assesses fold-assignment sensitivity for the fixed validation cohort only.",
            "The frozen base models are not refitted in this audit.",
            "The validation class prevalence is held fixed; prevalence uncertainty is not estimated.",
            "The validation landmark-selection shift remains present.",
            "Classes 1 and 2 are rare; calibration parameter stability must be reviewed with their counts.",
            "Only the published 6, 12, 24 and 48 anonymized time-step boundaries are evaluated.",
            "The official test partition remains unopened; no test metric is computed.",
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

    stamp = report["created_utc"]
    output_dir = output_root / stamp
    output_dir.mkdir(parents=True, exist_ok=False)
    report_path = output_dir / "calibration_fold_robustness_report.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print("CALIBRATION_FOLD_ROBUSTNESS_REPORT", report_path, flush=True)
    print(json.dumps(report, indent=2), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Repeated cross-fit robustness audit for SCANIA interval calibration"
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
        default=str(ROOT / "data/processed/scania_calibration_fold_robustness_v1"),
    )
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--random-state", type=int, default=20261216)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
