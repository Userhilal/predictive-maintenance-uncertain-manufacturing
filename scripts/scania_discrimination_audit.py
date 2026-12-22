"""Validation-only SCANIA discrimination and risk-ranking diagnostic.

Compare four already trained, Power-calibrated interval survival candidates
to an OOF no-feature class-prevalence reference on the same verified original
validation vehicles. Report four interval-horizon rankings, with paired,
class-stratified vehicle-bootstrap intervals for ROC-AUC/AP differences.

A vectorized tie-aware weighted bootstrap avoids re-sorting each resample.
No test files, deployment decisions, synthetic observations, or raw vehicle
predictions are read/generated/saved.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from scripts.scania_release_readiness import (
    EXPECTED_CLASS_COUNTS,
    MODEL_NAMES,
    ROOT,
    SCHEMES,
    _is_complete_power_fold_run,
    _read_authentic_model,
    prevalence_only_oof,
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

HORIZONS = (6, 12, 24, 48)
TOP_FRACTIONS = (0.01, 0.05, 0.10)


def _risk_by_horizon(probabilities, horizon):
    """Convert class 0..4 interval probabilities into event-by-horizon risk."""
    p = np.asarray(probabilities, dtype=np.float64)
    if (
        p.ndim != 2 or p.shape[1] != 5 or p.shape[0] == 0
        or not np.isfinite(p).all() or np.any(p < -1e-12)
        or np.any(p > 1.0 + 1e-12)
        or not np.allclose(p.sum(axis=1), 1.0, atol=1e-8, rtol=0.0)
    ):
        raise ValueError("Probability matrix must contain finite (n, 5) class distributions")
    if horizon not in HORIZONS:
        raise ValueError("Only anonymized horizons 6, 12, 24 and 48 are supported")
    cutoff = 4 - HORIZONS.index(horizon)
    return p[:, cutoff:].sum(axis=1)


def _event_by_horizon(labels, horizon):
    labels = np.asarray(labels, dtype=np.int64)
    if (
        labels.ndim != 1 or len(labels) == 0
        or np.any((labels < 0) | (labels > 4))
        or horizon not in HORIZONS
    ):
        raise ValueError("Observed interval labels and horizon are invalid")
    return (labels >= (4 - HORIZONS.index(horizon))).astype(np.int64)


def _classification_metrics(labels, scores):
    """ROC, average precision and top-ranked-vehicle capture with tie policy."""
    y = np.asarray(labels, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    if (
        y.ndim != 1 or s.shape != y.shape or len(y) < 2
        or not np.isfinite(s).all() or np.any((s < 0) | (s > 1))
        or np.any((y != 0) & (y != 1))
        or len(np.unique(y)) != 2
    ):
        raise ValueError("Ranking needs valid event probabilities and both event classes")
    n = len(y)
    positives = int(y.sum())
    prevalence = positives / n
    # Stable row-index order is a deterministic tie policy for the top-k
    # descriptive ranking. Tied top-k membership is not uniquely identified.
    order = np.argsort(-s, kind="mergesort")
    topk = {}
    for fraction in TOP_FRACTIONS:
        k = max(1, int(math.ceil(n * fraction)))
        hits = int(y[order[:k]].sum())
        precision = hits / k
        topk[f"{fraction:.0%}"] = {
            "vehicles": k,
            "observed_events_in_top_k": hits,
            "precision_at_k": float(precision),
            "event_recall_at_k": float(hits / positives),
            "lift_over_cohort_event_rate": float(precision / prevalence),
            "ties_at_cutoff_possible": bool(
                k < n and np.isclose(s[order[k - 1]], s[order[k]], rtol=0.0, atol=0.0)
            ),
        }
    return {
        "vehicles": n,
        "event_count": positives,
        "event_rate": float(prevalence),
        "roc_auc": float(roc_auc_score(y, s)),
        "average_precision": float(average_precision_score(y, s)),
        "top_k_ranking": topk,
    }


def _weighted_auc_ap_bootstrap(labels, scores, bootstrap_weights):
    """Vectorized, tie-aware ROC-AUC and AP on paired vehicle-resampling weights.

    Identical-score rows are grouped before computing thresholds, matching
    sklearn's binary ROC and average_precision conventions. Each bootstrap
    row preserves counts of the original interval classes, not recalibrated
    model parameters. The same weight matrix is reused for every candidate.
    """
    y = np.asarray(labels, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    weights = np.asarray(bootstrap_weights)
    if (
        y.ndim != 1 or len(y) < 2 or s.shape != y.shape
        or np.any((y != 0) & (y != 1))
        or not np.isfinite(s).all() or np.any((s < 0) | (s > 1))
        or weights.ndim != 2 or weights.shape[1] != len(y)
        or weights.shape[0] == 0
        or not np.issubdtype(weights.dtype, np.integer)
        or np.any(weights < 0)
        or not np.all(weights.sum(axis=1) == len(y))
    ):
        raise ValueError("Bootstrap ROC/AP needs valid labels, scores and count weights")
    order = np.argsort(-s, kind="mergesort")
    sorted_scores = s[order]
    # Group endpoints: one threshold per DISTINCT predicted probability.
    ends = np.r_[
        np.flatnonzero(sorted_scores[:-1] != sorted_scores[1:]),
        len(y) - 1,
    ]
    w = weights[:, order].astype(np.int64, copy=False)
    w_pos = w * y[order][None, :]
    cumulative_pos = np.cumsum(w_pos, axis=1)[:, ends]
    cumulative_all = np.cumsum(w, axis=1)[:, ends]
    n_pos = cumulative_pos[:, -1]
    n_neg = cumulative_all[:, -1] - n_pos
    if np.any(n_pos == 0) or np.any(n_neg == 0):
        raise ValueError("ROC/AP undefined: bootstrap draw lost an event class")
    tpr = cumulative_pos / n_pos[:, None]
    fpr = (cumulative_all - cumulative_pos) / n_neg[:, None]
    previous_tpr = np.concatenate((np.zeros((len(weights), 1)), tpr[:, :-1]), axis=1)
    previous_fpr = np.concatenate((np.zeros((len(weights), 1)), fpr[:, :-1]), axis=1)
    roc = np.sum(
        0.5 * (tpr + previous_tpr) * (fpr - previous_fpr),
        axis=1,
    )
    prev_pos = np.concatenate(
        (np.zeros((len(weights), 1), dtype=np.int64), cumulative_pos[:, :-1]),
        axis=1,
    )
    precision = np.divide(
        cumulative_pos,
        cumulative_all,
        out=np.zeros_like(tpr),
        where=cumulative_all > 0,
    )
    average_precision = np.sum(
        (cumulative_pos - prev_pos) / n_pos[:, None] * precision,
        axis=1,
    )
    return {"roc_auc": roc, "average_precision": average_precision}


def _paired_diagnostic(bootstrap_candidate, bootstrap_null, point_candidate, point_null):
    results = {}
    for key in ("roc_auc", "average_precision"):
        delta = bootstrap_candidate[key] - bootstrap_null[key]
        point = point_candidate[key] - point_null[key]
        results[key] = {
            "point_delta_candidate_minus_prevalence_baseline": float(point),
            "percentile_95_ci": [
                float(np.quantile(delta, 0.025)),
                float(np.quantile(delta, 0.975)),
            ],
            "fraction_bootstrap_deltas_above_zero_descriptive": float(np.mean(delta > 0)),
            "bootstrap_replicates": int(len(delta)),
            "confidence_note": (
                "Exploratory pointwise conditional percentile bootstrap interval; "
                "no adjustment for 4 models x 4 horizons or candidate selection."
            ),
        }
    return results


def run(args):
    started = time.perf_counter()
    data_dir = Path(args.data_dir).expanduser().resolve()
    schema_path = (
        Path(args.schema_audit).expanduser().resolve()
        if args.schema_audit else
        _latest_schema_audit(Path(args.schema_audit_root).expanduser().resolve())
    )
    schema = _verify_schema_audit(schema_path, data_dir)
    train_header = _read_header(data_dir / "train_operational_readouts.csv")
    vehicle_ids, raw_features, times, labels, sensor_names = (
        _load_validation_landmarks(data_dir, train_header)
    )
    counts = np.bincount(labels, minlength=5)
    if (
        len(vehicle_ids) != 5046 or tuple(counts) != EXPECTED_CLASS_COUNTS
        or len(sensor_names) != 105
        or args.folds != 5 or args.bootstrap_replicates < 100
    ):
        raise ValueError("Audited validation population, class support or design changed")

    candidate_probabilities = {}
    provenance = {}
    source_hash = None
    audit = Path(args.audit).expanduser().resolve()
    manifest = Path(args.manifest).expanduser().resolve()
    for scheme, run_dir in (
        ("terminal", Path(args.terminal_run).expanduser().resolve()),
        ("random_original", Path(args.random_run).expanduser().resolve()),
    ):
        training_report, params, evidence = _read_authentic_model(
            scheme, run_dir, data_dir, audit, manifest
        )
        if source_hash is None:
            source_hash = evidence["verified_training_source_sha256"]
        elif source_hash != evidence["verified_training_source_sha256"]:
            raise ValueError("The two candidate training runs use different original sources")
        feature_contract = (
            [f"sensor::{name}" for name in sensor_names]
            + ["current_age_time_step"]
            + [f"missing::{name}" for name in sensor_names]
        )
        if params["model_feature_names"].tolist() != feature_contract:
            raise ValueError(f"{scheme}: saved feature contract does not match validation")
        matrix, preprocessing = _preprocess_from_artifact(
            raw_features, times, params
        )
        hazards = _predict_base_hazards(matrix, params)
        provenance[scheme] = {
            "run_id": evidence["training_run_id"],
            "survival_parameters_sha256": evidence["survival_parameters_sha256"],
            "training_report_sha256": evidence["training_report_sha256"],
            "training_source_sha256": evidence["verified_training_source_sha256"],
            "preprocessing_audit": preprocessing,
            "model_retrained_in_audit": False,
            "train_landmark": training_report["target"]["landmark"],
        }
        for model_name in MODEL_NAMES:
            candidate = f"{scheme}::{model_name}::power"
            oof, folds, failures = _crossfit(
                hazards[model_name], labels, args.folds, args.random_state
            )
            if (
                oof["power_sensitivity"] is None
                or not _is_complete_power_fold_run(folds, failures, args.folds)
            ):
                raise RuntimeError(f"{candidate}: calibration OOF incomplete or unstable")
            candidate_probabilities[candidate] = oof["power_sensitivity"]

    if (
        provenance["terminal"]["survival_parameters_sha256"]
        == provenance["random_original"]["survival_parameters_sha256"]
    ):
        raise ValueError("Terminal and random models must have distinct model artifacts")

    null_probabilities = prevalence_only_oof(
        labels, folds=args.folds, seed=args.random_state
    )
    bootstrap_weights = _stratified_bootstrap_weights(
        labels, args.bootstrap_replicates, args.random_state + 93,
    )
    horizons = {}
    for horizon in HORIZONS:
        event_labels = _event_by_horizon(labels, horizon)
        null_risks = _risk_by_horizon(null_probabilities, horizon)
        null_points = _classification_metrics(event_labels, null_risks)
        null_bootstrap = _weighted_auc_ap_bootstrap(
            event_labels, null_risks, bootstrap_weights
        )
        candidates = {}
        for candidate, probs in candidate_probabilities.items():
            risks = _risk_by_horizon(probs, horizon)
            point = _classification_metrics(event_labels, risks)
            boot = _weighted_auc_ap_bootstrap(
                event_labels, risks, bootstrap_weights
            )
            candidates[candidate] = {
                "risk_ranking_metrics": point,
                "paired_minus_no_feature_reference": _paired_diagnostic(
                    boot, null_bootstrap, point, null_points
                ),
            }
        horizons[str(horizon)] = {
            "event_count": int(event_labels.sum()),
            "event_rate": float(event_labels.mean()),
            "no_feature_reference": null_points,
            "candidates": candidates,
        }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report = {
        "schema": "scania-validation-discrimination-v1",
        "status": "VALIDATION_ONLY_RISK_RANKING_COMPLETED_PENDING_REVIEW",
        "created_utc": stamp,
        "input_provenance": {
            "validation_schema_status": schema["status"],
            "validation_source_sha256": schema["source_sha256"],
            "training_runs": provenance,
            "vehicles": int(len(vehicle_ids)),
            "class_counts": {str(i): int(counts[i]) for i in range(5)},
        },
        "validation_design": {
            "deterministic_five_fold_vehicle_oof": True,
            "random_state": int(args.random_state),
            "bootstrap_replicates": int(args.bootstrap_replicates),
            "bootstrap_seed": int(args.random_state + 93),
            "class_count_fixed_in_paired_bootstrap": True,
            "same_validation_vehicles_and_folds_for_every_candidate": True,
            "baseline": "fold-fit class-frequency-only, no sensor inputs",
            "official_test_opened": False,
            "base_models_retrained": False,
            "individual_vehicle_predictions_saved": False,
            "synthetic_source_observations_created": False,
        },
        "horizons": horizons,
        "scientific_gate": {
            "status": "DESCRIPTIVE_DIAGNOSTIC_ONLY_NO_MODEL_ACCEPTANCE",
            "previous_release_skill_gate": "ALL_FOUR_CANDIDATES_FAILED_NLL_AND_BRIER_VERSUS_NULL",
            "model_frozen": False,
            "official_test_opened": False,
        },
        "caveats": [
            "This is internal out-of-fold validation and is not an independent final test.",
            "No automatic winner or acceptance; lower global NLL/Brier than a prevalence-only reference was not established previously.",
            "Ranking may have value even when global probability-loss skill is not established, but it must be interpreted as exploratory.",
            "PR-AUC (average precision) is prevalence-dependent; no event-class prevalence has been changed in this bootstrap.",
            "ROC-AUC/AP bootstrap intervals condition on fixed calibrated OOF predictions and the original interval-class counts.",
            "All 4 candidates and 4 horizons are examined; intervals are pointwise and are not multiplicity-adjusted.",
            "Vehicle-level top-k reporting uses stable original row order to break exact score ties, so top-k is not tie-invariant.",
            "No physical remaining useful life, exact repair time, or verified deployment/downtime benefit is established.",
        ],
        "runtime_seconds": round(time.perf_counter() - started, 3),
    }
    root = Path(args.output_root).expanduser().resolve()
    try:
        rel = root.relative_to(ROOT)
        subprocess.run(
            ["git", "check-ignore", "-q", "--", rel.as_posix()],
            cwd=ROOT, check=True,
        )
    except (ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit("Output must be in project Git-ignored data/processed/") from exc
    directory = root / stamp
    directory.mkdir(parents=True, exist_ok=False)
    path = directory / "discrimination_audit_report.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("SCANIA_DISCRIMINATION_AUDIT_REPORT", path, flush=True)
    print("STATUS", report["status"], flush=True)
    for horizon, item in horizons.items():
        ref = item["no_feature_reference"]
        print("HORIZON", horizon, "EVENTS", item["event_count"],
              "NULL_ROC", round(ref["roc_auc"], 6),
              "NULL_AP", round(ref["average_precision"], 6), flush=True)
        for candidate, result in item["candidates"].items():
            scores = result["risk_ranking_metrics"]
            print("CANDIDATE", horizon, candidate,
                  "ROC", round(scores["roc_auc"], 6),
                  "AP", round(scores["average_precision"], 6), flush=True)
    print("NO_FREEZE_NO_OFFICIAL_TEST", True, flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Validation-only SCANIA risk ranking at four published horizons"
    )
    parser.add_argument(
        "--data-dir", default=str(Path.home() / "Documents" / "2024-34-2" / "data")
    )
    parser.add_argument(
        "--terminal-run", default=str(
            ROOT / "data/processed/scania_rul_v1/20261215T234934677787Z"
        )
    )
    parser.add_argument(
        "--random-run", default=str(
            ROOT / "data/processed/scania_rul_random_landmark_v1/20261216T110204006015Z"
        )
    )
    parser.add_argument(
        "--schema-audit-root", default=str(
            ROOT / "data/processed/scania_validation_schema_audit_v1"
        )
    )
    parser.add_argument("--schema-audit", default=None)
    parser.add_argument("--audit", default=str(ROOT / "data/processed/scania_audit.json"))
    parser.add_argument(
        "--manifest", default=str(
            ROOT / "data/processed/scania_training_manifest/train_original_observation_manifest.csv"
        )
    )
    parser.add_argument(
        "--output-root", default=str(
            ROOT / "data/processed/scania_discrimination_audit_v1"
        )
    )
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--bootstrap-replicates", type=int, default=1000)
    parser.add_argument("--random-state", type=int, default=20261216)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
