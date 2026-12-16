"""Paired SCANIA risk-ranking and inspection-capacity review (validation only).

Computes ALL six comparisons among four existing, frozen Cox/Weibull
terminal/random-original-landmark candidates on the same official validation
vehicles. A single class-stratified paired vehicle bootstrap is reused for
ROC-AUC, average precision and top-1/5/10% event capture.

No new model training, official test access, source-data mutation, synthetic
observations, vehicle-level prediction export, model selection or freeze.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from scripts.scania_discrimination_audit import (
    HORIZONS,
    TOP_FRACTIONS,
    _classification_metrics,
    _event_by_horizon,
    _risk_by_horizon,
    _weighted_auc_ap_bootstrap,
)
from scripts.scania_release_readiness import (
    EXPECTED_CLASS_COUNTS,
    MODEL_NAMES,
    ROOT,
    _is_complete_power_fold_run,
    _read_authentic_model,
)
from src.prediction.scania.interval_calibration import (
    _crossfit,
    _latest_schema_audit,
    _load_validation_landmarks,
    _predict_base_hazards,
    _preprocess_from_artifact,
    _read_header,
    _verify_schema_audit,
)
from src.prediction.scania.power_calibration_validation import (
    _stratified_bootstrap_weights,
)

CANDIDATES = (
    "terminal::cox_ph::power",
    "terminal::weibull_aft::power",
    "random_original::cox_ph::power",
    "random_original::weibull_aft::power",
)


def _weighted_topk_event_counts(event_labels, scores, weights):
    """Capture counts after sampling with replacement, without expanded rows.

    Score ties are broken by ORIGINAL vehicle-row order. Repeated copies of a
    vehicle appear consecutively. This is deliberately a descriptive tie
    convention, not a physical maintenance priority.
    """
    y = np.asarray(event_labels, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    w = np.asarray(weights)
    if (
        y.ndim != 1 or len(y) < 2 or s.shape != y.shape
        or np.any((y != 0) & (y != 1)) or not (0 < y.sum() < len(y))
        or not np.isfinite(s).all() or np.any((s < 0.0) | (s > 1.0))
        or w.ndim != 2 or w.shape[1] != len(y) or w.shape[0] < 1
        or not np.issubdtype(w.dtype, np.integer) or np.any(w < 0)
        or np.any(w.sum(axis=1) != len(y))
    ):
        raise ValueError("Invalid binary outcomes, scores or vehicle-bootstrap weights")
    n = len(y)
    order = np.argsort(-s, kind="mergesort")
    sorted_y = y[order]
    sorted_weights = w[:, order].astype(np.int64, copy=False)
    accumulated = np.cumsum(sorted_weights, axis=1)
    accumulated_events = np.cumsum(sorted_weights * sorted_y[None, :], axis=1)
    event_counts = {}
    for fraction in TOP_FRACTIONS:
        k = max(1, int(math.ceil(n * fraction)))
        # With nonnegative integer multiplicities and total weight == n, a
        # boundary row always exists, even if many sampled weights are zero.
        at_cutoff = np.argmax(accumulated >= k, axis=1)
        row_index = np.arange(len(w))
        weighted_before = accumulated[row_index, at_cutoff] - sorted_weights[
            row_index, at_cutoff
        ]
        positives_before = accumulated_events[
            row_index, at_cutoff
        ] - sorted_weights[row_index, at_cutoff] * sorted_y[at_cutoff]
        captured = (
            positives_before
            + (k - weighted_before) * sorted_y[at_cutoff]
        )
        if np.any((captured < 0) | (captured > k)):
            raise RuntimeError("Top-k capture outside allowed range")
        event_counts[f"{fraction:.0%}"] = captured.astype(np.int64)
    return event_counts


def _paired_summary(left_point, right_point, left_boot, right_boot):
    left = np.asarray(left_boot, dtype=np.float64)
    right = np.asarray(right_boot, dtype=np.float64)
    if (
        left.shape != right.shape or left.ndim != 1 or len(left) < 100
        or not np.isfinite(left).all() or not np.isfinite(right).all()
        or not np.isfinite([left_point, right_point]).all()
    ):
        raise ValueError("Paired estimates must be aligned and finite")
    delta = left - right
    return {
        "left_minus_right_point_delta": float(left_point - right_point),
        "paired_percentile_95_ci": [
            float(np.quantile(delta, 0.025)),
            float(np.quantile(delta, 0.975)),
        ],
        "bootstrap_fraction_left_better_descriptive": float(np.mean(delta > 0.0)),
        "replicates": len(delta),
        "status": "EXPLORATORY_NOT_MULTIPLICITY_ADJUSTED",
    }


def _paired_capacity_comparison(left, right, event_count):
    """Compare rank metrics and capacity-limited event capture on same draws."""
    if event_count <= 0:
        raise ValueError("Observed event count must be positive")
    result = {
        "roc_auc": _paired_summary(
            left["point"]["roc_auc"],
            right["point"]["roc_auc"],
            left["bootstrap"]["roc_auc"],
            right["bootstrap"]["roc_auc"],
        ),
        "average_precision": _paired_summary(
            left["point"]["average_precision"],
            right["point"]["average_precision"],
            left["bootstrap"]["average_precision"],
            right["bootstrap"]["average_precision"],
        ),
        "capacity": {},
    }
    for fraction in TOP_FRACTIONS:
        key = f"{fraction:.0%}"
        point_left = left["point"]["top_k_ranking"][key]
        point_right = right["point"]["top_k_ranking"][key]
        k = point_left["vehicles"]
        if k != point_right["vehicles"]:
            raise ValueError("Paired top-k comparisons must share the same capacity")
        n_left = np.asarray(left["bootstrap_topk"][key], dtype=np.float64)
        n_right = np.asarray(right["bootstrap_topk"][key], dtype=np.float64)
        result["capacity"][key] = {
            "review_slots": k,
            "left_observed_events_captured": point_left["observed_events_in_top_k"],
            "right_observed_events_captured": point_right["observed_events_in_top_k"],
            "left_observed_non_events_in_review_slots": (
                k - point_left["observed_events_in_top_k"]
            ),
            "right_observed_non_events_in_review_slots": (
                k - point_right["observed_events_in_top_k"]
            ),
            "left_cutoff_ties_possible": point_left["ties_at_cutoff_possible"],
            "right_cutoff_ties_possible": point_right["ties_at_cutoff_possible"],
            "paired_extra_events_captured": _paired_summary(
                point_left["observed_events_in_top_k"],
                point_right["observed_events_in_top_k"],
                n_left,
                n_right,
            ),
            "paired_event_recall_delta": _paired_summary(
                point_left["event_recall_at_k"],
                point_right["event_recall_at_k"],
                n_left / event_count,
                n_right / event_count,
            ),
        }
    return result


def run(args):
    started = time.perf_counter()
    root_data = Path(args.data_dir).expanduser().resolve()
    audit_file = Path(args.audit).expanduser().resolve()
    manifest = Path(args.manifest).expanduser().resolve()
    schema_path = (
        Path(args.schema_audit).expanduser().resolve() if args.schema_audit
        else _latest_schema_audit(
            Path(args.schema_audit_root).expanduser().resolve()
        )
    )
    schema = _verify_schema_audit(schema_path, root_data)
    train_header = _read_header(root_data / "train_operational_readouts.csv")
    vehicle_ids, original_features, times, labels, sensor_names = (
        _load_validation_landmarks(root_data, train_header)
    )
    counts = np.bincount(labels, minlength=5)
    if (
        len(vehicle_ids) != 5046
        or tuple(counts) != EXPECTED_CLASS_COUNTS
        or len(sensor_names) != 105
        or args.folds != 5
        or not 100 <= args.bootstrap_replicates <= 5000
    ):
        raise ValueError("Audited validation cohort/folds/replicate count mismatch")

    probability_matrices = {}
    model_provenance = {}
    verified_sources = None
    for scheme, folder in (
        ("terminal", Path(args.terminal_run).expanduser().resolve()),
        ("random_original", Path(args.random_run).expanduser().resolve()),
    ):
        report, parameters, audit = _read_authentic_model(
            scheme, folder, root_data, audit_file, manifest
        )
        if verified_sources is None:
            verified_sources = audit["verified_training_source_sha256"]
        elif verified_sources != audit["verified_training_source_sha256"]:
            raise ValueError("Training candidates have incompatible original source hashes")
        names = (
            [f"sensor::{name}" for name in sensor_names]
            + ["current_age_time_step"]
            + [f"missing::{name}" for name in sensor_names]
        )
        if parameters["model_feature_names"].tolist() != names:
            raise ValueError("Training and validation feature order differ")
        prepared, preprocessing = _preprocess_from_artifact(
            original_features, times, parameters
        )
        hazards = _predict_base_hazards(prepared, parameters)
        model_provenance[scheme] = {
            "training_run_id": audit["training_run_id"],
            "training_report_sha256": audit["training_report_sha256"],
            "survival_parameters_sha256": audit["survival_parameters_sha256"],
            "verified_training_source_sha256": audit["verified_training_source_sha256"],
            "preprocessing_audit": preprocessing,
            "training_landmark": report["target"]["landmark"],
            "base_model_retrained": False,
        }
        for model_name in MODEL_NAMES:
            key = f"{scheme}::{model_name}::power"
            oof, fold_params, failed_folds = _crossfit(
                hazards[model_name], labels, args.folds, args.seed
            )
            if (
                oof["power_sensitivity"] is None
                or not _is_complete_power_fold_run(
                    fold_params, failed_folds, args.folds
                )
            ):
                raise RuntimeError(f"{key}: fold calibration failed or hit a bound")
            probability_matrices[key] = oof["power_sensitivity"]

    if set(probability_matrices) != set(CANDIDATES) or (
        model_provenance["terminal"]["survival_parameters_sha256"]
        == model_provenance["random_original"]["survival_parameters_sha256"]
    ):
        raise RuntimeError("Four distinct training-design candidate models are required")

    # One fixed resampling cohort for all six paired candidate contrasts and
    # every horizon, avoiding false independence from separate resampling.
    weights = _stratified_bootstrap_weights(
        labels, args.bootstrap_replicates, args.seed + 103
    )
    horizon_results = {}
    candidate_pairs = tuple(itertools.combinations(CANDIDATES, 2))
    for horizon in HORIZONS:
        y = _event_by_horizon(labels, horizon)
        if not (0 < y.sum() < len(y)):
            raise RuntimeError("ROC and AP require observed events and non-events")
        per_candidate = {}
        for key in CANDIDATES:
            scores = _risk_by_horizon(probability_matrices[key], horizon)
            per_candidate[key] = {
                "point": _classification_metrics(y, scores),
                "bootstrap": _weighted_auc_ap_bootstrap(y, scores, weights),
                "bootstrap_topk": _weighted_topk_event_counts(y, scores, weights),
            }
        pairs = {}
        for left, right in candidate_pairs:
            pairs[f"{left}__minus__{right}"] = {
                "left": left,
                "right": right,
                **_paired_capacity_comparison(
                    per_candidate[left], per_candidate[right], int(y.sum())
                ),
            }
        horizon_results[str(horizon)] = {
            "observed_event_count": int(y.sum()),
            "observed_event_rate": float(y.mean()),
            "candidate_point_metrics": {
                name: per_candidate[name]["point"] for name in CANDIDATES
            },
            "all_six_pairwise_candidate_contrasts": pairs,
        }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report = {
        "schema": "scania-paired-ranking-capacity-v1",
        "status": "VALIDATION_ONLY_PAIRED_RANKING_COMPLETED_REVIEW_REQUIRED",
        "created_utc": stamp,
        "validation": {
            "vehicles": int(len(vehicle_ids)),
            "class_counts": {str(i): int(counts[i]) for i in range(5)},
            "source_sha256": schema["source_sha256"],
            "schema_status": schema["status"],
        },
        "model_provenance": model_provenance,
        "design": {
            "frozen_base_models": True,
            "same_original_validation_vehicles_for_each_candidate": True,
            "same_vehicle_level_stratified_oof_folds": True,
            "folds": args.folds,
            "seed": args.seed,
            "bootstrap_replicates": args.bootstrap_replicates,
            "bootstrap_seed": args.seed + 103,
            "bootstrap_resampling": "paired vehicle multiplicity, class-count stratified",
            "all_candidate_pairs": [list(x) for x in candidate_pairs],
            "all_four_published_horizons": list(HORIZONS),
            "inspection_capacity_fracs_exploratory": list(TOP_FRACTIONS),
            "original_source_rows_modified": False,
            "official_test_opened": False,
            "synthetic_observations_generated": False,
            "individual_predictions_saved": False,
        },
        "horizons": horizon_results,
        "science_and_release": {
            "classification": "EXPLORATORY_POST_HOC_VALIDATION_COMPARISONS",
            "original_null_skill_gate": "FAILED_FOR_ALL_FOUR_CANDIDATES",
            "predeclared_costs_or_maintenance_budget_provided": False,
            "capacity_percentages": "descriptive review slots, not approved operating policy",
            "multiplicity_adjusted": False,
            "candidate_selected": None,
            "calibrator_frozen": False,
            "official_test_access": "BLOCKED",
            "integration_complete": False,
        },
        "limitations": [
            "Candidate pairs and capacity plots are exploratory after reviewing earlier validation outcomes.",
            "The six contrasts at four horizons and three capacities involve many comparisons; intervals are unadjusted.",
            "Bootstrap resamples fixed OOF calibrated predictions and class counts; it does not refit base models or calibrators.",
            "Top-k exact-score ties are resolved by stable original-row order, not a justified operational policy.",
            "Non-events in top-k are observed non-events under this label proxy; they are not measured inspection costs or causal false alerts.",
            "At most four anonymized repair/replacement horizons are evaluated, not exact physical remaining useful life.",
            "Original joint NLL/Brier no-feature benchmark is unpassed; ranking discrimination cannot override this.",
            "No candidate may be deployed, frozen or evaluated on the official test from this audit alone.",
        ],
        "runtime_seconds": round(time.perf_counter() - started, 3),
    }
    output_root = Path(args.output_root).expanduser().resolve()
    try:
        relative = output_root.relative_to(ROOT)
        subprocess.run(
            ["git", "check-ignore", "-q", "--", relative.as_posix()],
            cwd=ROOT, check=True,
        )
    except (ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit("Output must be in project Git-ignored data/processed/") from exc
    directory = output_root / stamp
    directory.mkdir(parents=True, exist_ok=False)
    path = directory / "paired_ranking_capacity_report.json"
    path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print("SCANIA_PAIRED_RANKING_CAPACITY_REPORT", path, flush=True)
    print("STATUS", report["status"], flush=True)
    for horizon, part in horizon_results.items():
        print("HORIZON", horizon, "EVENTS", part["observed_event_count"],
              "PAIRS", len(part["all_six_pairwise_candidate_contrasts"]), flush=True)
    print("NO_FREEZE_NO_OFFICIAL_TEST", True, flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Pairwise SCANIA risk ranking and top-k capacity, validation only"
    )
    parser.add_argument("--data-dir", default=str(
        Path.home() / "Documents" / "2024-34-2" / "data"))
    parser.add_argument("--terminal-run", default=str(
        ROOT / "data/processed/scania_rul_v1/20261215T234934677787Z"))
    parser.add_argument("--random-run", default=str(
        ROOT / "data/processed/scania_rul_random_landmark_v1/20261216T110204006015Z"))
    parser.add_argument("--schema-audit", default=None)
    parser.add_argument("--schema-audit-root", default=str(
        ROOT / "data/processed/scania_validation_schema_audit_v1"))
    parser.add_argument("--audit", default=str(
        ROOT / "data/processed/scania_audit.json"))
    parser.add_argument("--manifest", default=str(
        ROOT / "data/processed/scania_training_manifest/train_original_observation_manifest.csv"))
    parser.add_argument("--output-root", default=str(
        ROOT / "data/processed/scania_paired_ranking_capacity_v1"))
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--bootstrap-replicates", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261216)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
