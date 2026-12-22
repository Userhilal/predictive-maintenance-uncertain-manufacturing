"""Unstratified paired-bootstrap prevalence audit for SCANIA interval models.

This audit reuses *actual official validation vehicles* and fixed cross-fitted
predictions from the frozen Cox PH and Weibull AFT models. It samples the
empirical vehicle cohort with replacement without fixing class counts, and
reports rare-class and equal-class-weight diagnostics. No synthetic data or
official test records are generated or read.

The resampling quantifies empirical-cohort sampling sensitivity, not an
estimate of an unknown deployment population's prevalence.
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
from .power_calibration_validation import (
    _row_metric_components,
    _validate_probabilities,
)

ROOT = Path(__file__).resolve().parents[3]
CLASSES = tuple(range(5))
HORIZONS = ("6", "12", "24", "48")
LOSSES = ("interval_negative_log_likelihood", "multiclass_brier_score")
EPS = 1e-12


def _unstratified_bootstrap_weights(labels, replicates, seed):
    """Sample observed vehicles iid with replacement, without fixed class counts."""
    labels = np.asarray(labels, dtype=np.int64)
    if (
        labels.ndim != 1 or len(labels) < 5
        or np.any(~np.isin(labels, CLASSES))
        or any(np.sum(labels == k) == 0 for k in CLASSES)
    ):
        raise ValueError("Observed cohort must contain all five interval classes")
    if not isinstance(replicates, (int, np.integer)) or replicates < 100:
        raise ValueError("At least 100 unstratified bootstrap replicates are required")
    rng = np.random.default_rng(seed)
    probabilities = np.full(len(labels), 1.0 / len(labels), dtype=np.float64)
    # Multinomial count vectors are equivalent to drawing n observed vehicles
    # with replacement, but avoid storing repeated vehicle-row indices.
    weights = rng.multinomial(
        len(labels), probabilities, size=int(replicates)
    ).astype(np.int32, copy=False)
    if weights.shape != (replicates, len(labels)) or np.any(
        weights.sum(axis=1) != len(labels)
    ):
        raise RuntimeError("Invalid unstratified vehicle bootstrap")
    return weights


def _metric_summary(point, values, *, min_valid=20):
    values = np.asarray(values, dtype=np.float64)
    good = np.isfinite(values)
    valid = values[good]
    report = {
        "point_estimate_left_minus_right": float(point),
        "valid_replicates": int(good.sum()),
        "missing_replicates": int(len(values) - good.sum()),
        "bootstrap_fraction_delta_below_zero": (
            float(np.mean(valid < 0)) if len(valid) else None
        ),
    }
    if len(valid) < min_valid:
        report["status"] = "INSUFFICIENT_BOOTSTRAP_SUPPORT"
        report["percentile_95_ci"] = None
    else:
        report["status"] = "BOOTSTRAP_INTERVAL_AVAILABLE"
        report["percentile_95_ci"] = [
            float(np.quantile(valid, 0.025)),
            float(np.quantile(valid, 0.975)),
        ]
    return report


def _prevalence_diagnostics(labels, weights):
    """Describe sampling variation in the five original observed class counts."""
    labels = np.asarray(labels, dtype=np.int64)
    weights = np.asarray(weights, dtype=np.int32)
    if weights.ndim != 2 or weights.shape[1] != len(labels):
        raise ValueError("Bootstrap weight dimensions mismatch")
    n = len(labels)
    counts = np.column_stack([
        weights[:, labels == klass].sum(axis=1) for klass in CLASSES
    ])
    if not np.all(counts.sum(axis=1) == n):
        raise ValueError("Bootstrap count vectors do not sum to the original cohort")
    out = {}
    for klass in CLASSES:
        observed = int(np.sum(labels == klass))
        draws = counts[:, klass]
        out[str(klass)] = {
            "observed_count": observed,
            "observed_fraction": float(observed / n),
            "bootstrap_count_percentile_95": [
                float(np.quantile(draws, 0.025)),
                float(np.quantile(draws, 0.975)),
            ],
            "replicates_without_class": int(np.sum(draws == 0)),
        }
    events = {}
    for index, horizon in enumerate(HORIZONS):
        eligible = labels >= (4 - index)
        draws = weights[:, eligible].sum(axis=1)
        events[horizon] = {
            "observed_event_count": int(eligible.sum()),
            "observed_event_rate": float(eligible.mean()),
            "bootstrap_event_rate_percentile_95": [
                float(np.quantile(draws / n, 0.025)),
                float(np.quantile(draws / n, 0.975)),
            ],
        }
    return {
        "method": "unstratified vehicle-level empirical bootstrap",
        "source": "actual aligned validation vehicles, with replacement",
        "class_counts_not_fixed": True,
        "class_counts": out,
        "event_by_horizon": events,
    }


def _paired_prevalence_comparison(
    labels, left_probabilities, right_probabilities, weights, *, left_name, right_name
):
    """Paired unstratified bootstrap for losses and equal-class-weight diagnostics.

    The same observed vehicle resample is used for both candidates. Rare-class
    bootstrap means are omitted (not imputed) when that resample lacks a class.
    """
    labels = np.asarray(labels, dtype=np.int64)
    left = _validate_probabilities(labels, left_probabilities, left_name)
    right = _validate_probabilities(labels, right_probabilities, right_name)
    w = np.asarray(weights)
    if (
        w.ndim != 2 or w.shape[1] != len(labels) or w.shape[0] < 100
        or not np.issubdtype(w.dtype, np.integer)
        or np.any(w < 0) or not np.all(w.sum(axis=1) == len(labels))
    ):
        raise ValueError("Bootstrap weights must be nonnegative vehicle multiplicities")
    n = len(labels)
    lp = _row_metric_components(labels, left)
    rp = _row_metric_components(labels, right)
    primary = {}
    by_class = {str(klass): {"observed_vehicles": int(np.sum(labels == klass))} for klass in CLASSES}
    macro = {}

    for metric in LOSSES:
        delta = lp[metric] - rp[metric]
        primary[metric] = _metric_summary(
            float(delta.mean()), (w @ delta) / n
        )
        class_point = []
        class_draws = []
        for klass in CLASSES:
            mask = labels == klass
            count = int(mask.sum())
            if not count:
                raise ValueError("All five classes must be represented")
            point = float(delta[mask].mean())
            resampled_counts = w[:, mask].sum(axis=1)
            resampled_sums = w[:, mask] @ delta[mask]
            values = np.full(w.shape[0], np.nan, dtype=np.float64)
            positive = resampled_counts > 0
            values[positive] = resampled_sums[positive] / resampled_counts[positive]
            by_class[str(klass)][metric] = _metric_summary(point, values)
            class_point.append(point)
            class_draws.append(values)

        # This is a descriptive equal-class-weight stress diagnostic, not an
        # estimator of the true deployment prevalence.
        class_matrix = np.column_stack(class_draws)
        complete = np.all(np.isfinite(class_matrix), axis=1)
        macro_values = np.full(w.shape[0], np.nan, dtype=np.float64)
        macro_values[complete] = class_matrix[complete].mean(axis=1)
        macro[metric] = _metric_summary(
            float(np.mean(class_point)), macro_values
        )

    boundaries = {}
    for index, horizon in enumerate(HORIZONS):
        left_h = lp["horizons"][horizon]
        right_h = rp["horizons"][horizon]
        boundary = {}
        for metric in ("binary_brier", "binary_log_loss"):
            delta = left_h[metric] - right_h[metric]
            boundary[metric] = _metric_summary(
                float(delta.mean()), (w @ delta) / n
            )
        observed = (labels >= (4 - index)).astype(np.float64)
        sample_observed = (w @ observed) / n
        l_event = left_h["predicted_event"]
        r_event = right_h["predicted_event"]
        point = (
            abs(float(l_event.mean() - observed.mean()))
            - abs(float(r_event.mean() - observed.mean()))
        )
        bootstrap = (
            np.abs((w @ l_event) / n - sample_observed)
            - np.abs((w @ r_event) / n - sample_observed)
        )
        boundary["absolute_event_rate_gap"] = _metric_summary(point, bootstrap)
        boundaries[horizon] = boundary

    return {
        "status": "UNSTRATIFIED_PAIRED_BOOTSTRAP_COMPLETED",
        "comparison": f"{left_name} minus {right_name}",
        "negative_delta_favours": left_name,
        "positive_delta_favours": right_name,
        "primary_losses": primary,
        "equal_class_weight_losses_exploratory": macro,
        "within_class_losses": by_class,
        "boundary_losses_and_calibration_gaps": boundaries,
        "bootstrap_replicates": int(w.shape[0]),
        "bootstrap_type": (
            "Same vehicle-resampling weights for both candidates; "
            "class counts can fluctuate naturally."
        ),
        "class_balanced_warning": (
            "Equal-class-weight losses are stress diagnostics, not estimates "
            "of population prevalence or deployment performance."
        ),
    }


def run(args):
    start = time.perf_counter()
    data_dir = Path(args.data_dir).expanduser().resolve()
    schema_path = (
        Path(args.schema_audit).expanduser().resolve() if args.schema_audit
        else _latest_schema_audit(Path(args.schema_audit_root).expanduser().resolve())
    )
    schema = _verify_schema_audit(schema_path, data_dir)
    run_dir = (
        Path(args.run_dir).expanduser().resolve() if args.run_dir
        else _latest_directory(
            Path(args.training_root).expanduser().resolve(),
            ("survival_report.json", "survival_parameters.npz"),
        )
    )
    _, params, provenance = _load_training_models(
        run_dir, data_dir,
        Path(args.audit).expanduser().resolve(),
        Path(args.manifest).expanduser().resolve(),
    )
    train_header = _read_header(data_dir / "train_operational_readouts.csv")
    vehicle_ids, features, landmark_times, labels, sensor_names = (
        _load_validation_landmarks(data_dir, train_header)
    )
    expected_features = (
        [f"sensor::{name}" for name in sensor_names] + ["current_age_time_step"]
        + [f"missing::{name}" for name in sensor_names]
    )
    if len(sensor_names) != 105 or params["model_feature_names"].tolist() != expected_features:
        raise ValueError("Validation features differ from the authenticated model contract")
    counts = np.bincount(labels, minlength=5)
    if (
        args.folds < 2 or np.any(counts < args.folds)
        or args.bootstrap_replicates < 100
    ):
        raise ValueError("Invalid fold count or bootstrap replicate count")

    x, preprocess_audit = _preprocess_from_artifact(features, landmark_times, params)
    hazards = _predict_base_hazards(x, params)
    weights = _unstratified_bootstrap_weights(
        labels, args.bootstrap_replicates, args.random_state + 51
    )
    prevalence = _prevalence_diagnostics(labels, weights)
    oof = {}
    model_results = {}
    for model_name in ("cox_ph", "weibull_aft"):
        try:
            output, fold_parameters, failures = _crossfit(
                hazards[model_name], labels, args.folds, args.random_state
            )
        except (CalibrationSupportError, RuntimeError, ValueError) as exc:
            output, fold_parameters, failures = None, [], [{"error": str(exc)}]
        oof[model_name] = output
        model_results[model_name] = {
            "status": "CROSS_FITTED" if output is not None else "BLOCKED",
            "power_status": (
                "AVAILABLE" if output is not None and
                output["power_sensitivity"] is not None else "BLOCKED"
            ),
            "power_failures": failures,
            "folds": len(fold_parameters),
        }

    comparisons = {}
    for name, model_name in (("cox_power_vs_intercept", "cox_ph"),
                             ("weibull_power_vs_intercept", "weibull_aft")):
        output = oof[model_name]
        if output is None or output["power_sensitivity"] is None:
            comparisons[name] = {"status": "BLOCKED_MODEL_CALIBRATION"}
            continue
        comparisons[name] = _paired_prevalence_comparison(
            labels, output["power_sensitivity"], output["intercept_only"],
            weights, left_name=f"{model_name} power",
            right_name=f"{model_name} intercept-only"
        )
    if all(
        oof.get(name) is not None and oof[name]["power_sensitivity"] is not None
        for name in ("cox_ph", "weibull_aft")
    ):
        comparisons["cox_vs_weibull_power"] = _paired_prevalence_comparison(
            labels,
            oof["cox_ph"]["power_sensitivity"],
            oof["weibull_aft"]["power_sensitivity"],
            weights, left_name="Cox PH power", right_name="Weibull AFT power",
        )
    else:
        comparisons["cox_vs_weibull_power"] = {"status": "BLOCKED_MODEL_CALIBRATION"}

    all_complete = all(
        item.get("status") == "UNSTRATIFIED_PAIRED_BOOTSTRAP_COMPLETED"
        for item in comparisons.values()
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report = {
        "schema": "scania-prevalence-sensitivity-v1",
        "status": (
            "EMPIRICAL_PREVALENCE_SENSITIVITY_COMPLETED_PENDING_REVIEW"
            if all_complete else "EMPIRICAL_PREVALENCE_SENSITIVITY_PARTIAL_BLOCKED"
        ),
        "created_utc": stamp,
        "cohort": {
            "vehicles": len(vehicle_ids),
            "class_counts": {str(k): int(counts[k]) for k in CLASSES},
            "landmark": "last supplied original validation readout per vehicle",
        },
        "validation_schema_audit": {
            "status": schema["status"],
            "source_sha256": schema["source_sha256"],
        },
        "frozen_training": {
            "training_run_id": provenance["training_run_id"],
            "training_report_sha256": provenance["training_report_sha256"],
            "survival_parameters_sha256": provenance["survival_parameters_sha256"],
            "verified_training_source_sha256": provenance["verified_training_source_sha256"],
            "preprocessing_audit": preprocess_audit,
            "base_models_retrained": False,
        },
        "design": {
            "folds": args.folds,
            "seed": args.random_state,
            "replicates": args.bootstrap_replicates,
            "bootstrap_seed": args.random_state + 51,
            "same_oof_fold_seed_as_prior_primary_audit": True,
            "sampling": "unstratified with replacement from actual validation vehicles",
            "official_test_opened": False,
            "synthetic_observations_generated": False,
            "source_rows_modified": False,
            "individual_predictions_saved": False,
        },
        "model_gates": model_results,
        "bootstrap_class_prevalence": prevalence,
        "comparisons": comparisons,
        "interpretation": (
            "Paired percentile intervals conditional on the existing fixed OOF "
            "predictions and the empirical validation cohort; no p-values or "
            "automatic model selection. Class counts vary across resamples."
        ),
        "limitations": [
            "This is empirical validation-cohort sampling variability, not an estimate of an unknown deployment class prevalence.",
            "Unstratified bootstrap permits rare classes to be absent in some draws; corresponding within-class and macro draws are excluded and their counts reported.",
            "Equal-class-weight metrics are descriptive stress checks, not population or deployment performance estimates.",
            "The same validation cohort and OOF predictions are reused; this does not include base model or calibrator refitting uncertainty.",
            "Random landmark training-versus-validation shift requires a separate original-readout candidate evaluation (PR #86).",
            "Classes 1 and 2 contain only 16 and 14 observed vehicles.",
            "Only four anonymized horizons 6, 12, 24 and 48 are evaluated.",
            "Official test remains unopened, no exact physical RUL claim is made.",
        ],
        "runtime_seconds": round(time.perf_counter() - start, 3),
    }
    output_root = Path(args.output_root).expanduser().resolve()
    try:
        rel = output_root.relative_to(ROOT)
        subprocess.run(
            ["git", "check-ignore", "-q", "--", rel.as_posix()],
            cwd=ROOT, check=True,
        )
    except (subprocess.CalledProcessError, ValueError) as exc:
        raise SystemExit("Output must be under a Git-ignored project path") from exc
    output_dir = output_root / stamp
    output_dir.mkdir(parents=True, exist_ok=False)
    path = output_dir / "prevalence_sensitivity_report.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("PREVALENCE_SENSITIVITY_REPORT", path, flush=True)
    print(json.dumps(report, indent=2), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="SCANIA unstratified empirical prevalence sensitivity"
    )
    parser.add_argument(
        "--data-dir", default=str(Path.home() / "Documents" / "2024-34-2" / "data"),
    )
    parser.add_argument("--schema-audit", default=None)
    parser.add_argument("--schema-audit-root",
                        default=str(ROOT / "data/processed/scania_validation_schema_audit_v1"))
    parser.add_argument("--training-root",
                        default=str(ROOT / "data/processed/scania_rul_v1"))
    parser.add_argument("--run-dir", default=None)
    parser.add_argument("--audit",
                        default=str(ROOT / "data/processed/scania_audit.json"))
    parser.add_argument("--manifest", default=str(
        ROOT / "data/processed/scania_training_manifest/train_original_observation_manifest.csv"))
    parser.add_argument("--output-root", default=str(
        ROOT / "data/processed/scania_prevalence_sensitivity_v1"))
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--bootstrap-replicates", type=int, default=1000)
    parser.add_argument("--random-state", type=int, default=20261216)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
