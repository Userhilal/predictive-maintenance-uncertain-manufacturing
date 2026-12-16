"""One-command, validation-only SCANIA model-selection readiness audit.

Recompare terminal-training and random-observed-landmark training on the SAME
official validation vehicle cohort and the SAME cross-fitting folds. Contrast
every candidate with a fold-fit prevalence-only null model. Do not read the
official test or write a frozen/deployed model. The official test remains
blocked until a separately reviewed freeze and test protocol exist.

All probabilities are transient in memory, and reports contain only aggregate
metrics and authenticated model hashes.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.model_selection import StratifiedKFold

from src.prediction.scania.interval_calibration import (
    CalibrationSupportError,
    _crossfit,
    _latest_schema_audit,
    _load_training_models,
    _load_validation_landmarks,
    _metrics,
    _predict_base_hazards,
    _preprocess_from_artifact,
    _read_header,
    _verify_schema_audit,
)
from src.prediction.scania.power_calibration_validation import (
    _paired_stratified_prediction_bootstrap,
    _stratified_bootstrap_weights,
)

ROOT = Path(__file__).resolve().parents[1]
MODEL_NAMES = ("cox_ph", "weibull_aft")
SCHEMES = ("terminal", "random_original")
EXPECTED_CLASS_COUNTS = (4910, 16, 14, 30, 76)


def prevalence_only_oof(labels, folds=5, seed=20261216):
    """Fold-fit, no-feature reference: estimates class priors ONLY on fit folds."""
    labels = np.asarray(labels, dtype=np.int64)
    if (
        labels.ndim != 1 or len(labels) < 5
        or np.any((labels < 0) | (labels > 4))
        or np.any(np.bincount(labels, minlength=5) < folds)
    ):
        raise ValueError("Each observed interval class must support every fold")
    out = np.full((len(labels), 5), np.nan, dtype=np.float64)
    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    for train, held_out in splitter.split(np.zeros(len(labels)), labels):
        fit_frequency = np.bincount(labels[train], minlength=5).astype(np.float64)
        if np.any(fit_frequency <= 0):
            raise ValueError("No-feature reference lacks training-class support")
        fit_frequency /= len(train)
        out[held_out] = fit_frequency
    if not np.isfinite(out).all() or not np.allclose(out.sum(axis=1), 1.0):
        raise RuntimeError("Invalid prevalence-only cross-fitting predictions")
    return out


def _is_complete_power_fold_run(fold_parameters, failures, expected_folds):
    """Fail closed on fit failures or optimizer boundary hits."""
    if failures or len(fold_parameters) != expected_folds:
        return False
    for item in fold_parameters:
        power = item.get("power_sensitivity", {})
        intercept = item.get("intercept_only", {})
        if (
            power.get("optimizer_success") is not True
            or power.get("boundary_hit") is not False
            or intercept.get("optimizer_success") is not True
            or intercept.get("boundary_hit") is not False
        ):
            return False
    return True


def _quality_vs_no_feature(comparison):
    """Conservative internal gate: candidate must beat no-feature on BOTH losses."""
    if comparison.get("status") != "PAIRED_STRATIFIED_BOOTSTRAP_COMPLETED":
        return {
            "passed_internal_gate": False,
            "reason": "Paired comparison is incomplete",
        }
    main = comparison["metrics"]
    notes = {}
    passed = True
    for key in ("interval_negative_log_likelihood", "multiclass_brier_score"):
        point = main[key]["point_estimate_left_minus_right"]
        bounds = main[key]["percentile_95_ci"]
        supports = bool(point < 0.0 and bounds[1] < 0.0)
        notes[key] = {
            "point_estimate_candidate_minus_prevalence_only": float(point),
            "percentile_95_ci": bounds,
            "interval_strictly_favours_candidate": supports,
        }
        passed = passed and supports
    return {
        "passed_internal_gate": passed,
        "metrics": notes,
        "interpretation": (
            "Exploratory validation-only gate, unadjusted for multiple "
            "candidate selection; NOT sufficient for freeze or test opening."
        ),
    }


def _read_authentic_model(scheme, run_dir, data_dir, audit_path, manifest_path):
    training_report, params, provenance = _load_training_models(
        run_dir, data_dir, audit_path, manifest_path
    )
    landmark = training_report.get("target", {}).get("landmark", "")
    if scheme == "random_original":
        selection = training_report.get("landmark_selection_protocol", {})
        if (
            selection.get("selected_readout_is_an_original_sensor_row") is not True
            or selection.get("uses_validation_labels") is not False
            or selection.get("uses_test_files") is not False
            or selection.get("creates_synthetic_sensor_data") is not False
            or "random" not in landmark.lower()
        ):
            raise ValueError("Random model lacks its original-readout provenance gate")
    elif scheme == "terminal":
        if "last" not in landmark.lower() and "terminal" not in landmark.lower():
            raise ValueError("Terminal model lacks its terminal-readout provenance")
    return training_report, params, provenance


def _summary_metric(labels, probabilities):
    m = _metrics(labels, probabilities)
    return {
        "interval_negative_log_likelihood": float(
            m["interval_negative_log_likelihood"]
        ),
        "multiclass_brier_score": float(m["multiclass_brier_score"]),
        "horizons": {
            key: {
                field: float(m["horizon_diagnostics"][key][field])
                for field in (
                    "binary_brier",
                    "binary_log_loss",
                    "event_rate_gap_predicted_minus_observed",
                    "observed_event_rate",
                    "predicted_event_rate",
                )
                if field in m["horizon_diagnostics"][key]
            }
            for key in ("6", "12", "24", "48")
        },
    }


def _compare(labels, left, right, weights, left_name, right_name):
    return _paired_stratified_prediction_bootstrap(
        labels, left, right,
        left_name=left_name,
        right_name=right_name,
        bootstrap_weights=weights,
    )


def run(args):
    started = time.perf_counter()
    data_dir = Path(args.data_dir).expanduser().resolve()
    audit_path = Path(args.audit).expanduser().resolve()
    manifest_path = Path(args.manifest).expanduser().resolve()
    terminal_run = Path(args.terminal_run).expanduser().resolve()
    random_run = Path(args.random_run).expanduser().resolve()

    if terminal_run == random_run:
        raise ValueError("Terminal and random candidate artifact paths must differ")

    schema_path = (
        Path(args.schema_audit).expanduser().resolve() if args.schema_audit
        else _latest_schema_audit(
            Path(args.schema_audit_root).expanduser().resolve()
        )
    )
    schema_report = _verify_schema_audit(schema_path, data_dir)

    train_header = _read_header(data_dir / "train_operational_readouts.csv")
    ids, features, times, labels, sensor_names = _load_validation_landmarks(
        data_dir, train_header
    )
    counts = np.bincount(labels, minlength=5)
    if len(ids) != 5046 or tuple(counts) != EXPECTED_CLASS_COUNTS:
        raise ValueError("Validation cohort diverges from the audited original labels")
    if (
        args.folds != 5
        or args.bootstrap_replicates < 100
        or not np.isfinite(features[~np.isnan(features)]).all()
        or len(sensor_names) != 105
    ):
        raise ValueError("Invalid fixed OOF design, replicate count or sensor contract")

    model_runs = {}
    source_hashes = None
    candidate_predictions = {}
    summaries = {}
    for scheme, run_dir in (("terminal", terminal_run), ("random_original", random_run)):
        training_report, params, provenance = _read_authentic_model(
            scheme, run_dir, data_dir, audit_path, manifest_path
        )
        saved_names = (
            [f"sensor::{name}" for name in sensor_names]
            + ["current_age_time_step"]
            + [f"missing::{name}" for name in sensor_names]
        )
        if params["model_feature_names"].tolist() != saved_names:
            raise ValueError(f"{scheme}: model and validation sensor order differ")
        if source_hashes is None:
            source_hashes = provenance["verified_training_source_sha256"]
        elif source_hashes != provenance["verified_training_source_sha256"]:
            raise ValueError("Terminal/random models have different source fingerprints")

        matrix, preprocessing = _preprocess_from_artifact(features, times, params)
        hazards = _predict_base_hazards(matrix, params)
        model_runs[scheme] = {
            "training_run_id": provenance["training_run_id"],
            "training_report_sha256": provenance["training_report_sha256"],
            "survival_parameters_sha256": provenance["survival_parameters_sha256"],
            "verified_training_source_sha256": provenance["verified_training_source_sha256"],
            "preprocessing_audit": preprocessing,
            "training_landmark_definition": training_report["target"]["landmark"],
            "official_validation_used_in_training": False,
            "official_test_used_in_training": False,
        }

        for name in MODEL_NAMES:
            label = f"{scheme}::{name}"
            try:
                oof, folds, failures = _crossfit(
                    hazards[name], labels, args.folds, args.random_state
                )
            except (CalibrationSupportError, RuntimeError, ValueError) as exc:
                raise RuntimeError(f"{label} cross-fitting blocked: {exc}") from exc
            if oof["power_sensitivity"] is None or not _is_complete_power_fold_run(
                folds, failures, args.folds
            ):
                raise RuntimeError(f"{label} power calibration is not stable on all folds")
            candidates = {
                "power": oof["power_sensitivity"],
                "intercept_only": oof["intercept_only"],
            }
            for method, p in candidates.items():
                key = f"{label}::{method}"
                candidate_predictions[key] = p
                summaries[key] = _summary_metric(labels, p)

    if (
        model_runs["terminal"]["training_run_id"]
        == model_runs["random_original"]["training_run_id"]
        or model_runs["terminal"]["survival_parameters_sha256"]
        == model_runs["random_original"]["survival_parameters_sha256"]
    ):
        raise ValueError("Random and terminal artifacts are not distinct fitted models")

    reference = prevalence_only_oof(labels, args.folds, args.random_state)
    reference_metrics = _summary_metric(labels, reference)
    weights = _stratified_bootstrap_weights(
        labels, args.bootstrap_replicates, args.random_state + 71
    )
    comparisons = {}
    gate_results = {}
    for candidate, p in candidate_predictions.items():
        if not candidate.endswith("::power"):
            continue
        comparison_key = f"{candidate}__minus_prevalence_only"
        comparison = _compare(
            labels, p, reference, weights, candidate, "fold-fit prevalence-only"
        )
        comparisons[comparison_key] = comparison
        gate_results[candidate] = _quality_vs_no_feature(comparison)

    for name in MODEL_NAMES:
        terminal_key = f"terminal::{name}::power"
        random_key = f"random_original::{name}::power"
        comparisons[f"random_minus_terminal::{name}"] = _compare(
            labels,
            candidate_predictions[random_key],
            candidate_predictions[terminal_key],
            weights,
            random_key,
            terminal_key,
        )

    for scheme in SCHEMES:
        comparisons[f"{scheme}::cox_minus_weibull_power"] = _compare(
            labels,
            candidate_predictions[f"{scheme}::cox_ph::power"],
            candidate_predictions[f"{scheme}::weibull_aft::power"],
            weights,
            f"{scheme}::cox_ph::power",
            f"{scheme}::weibull_aft::power",
        )

    passed = [name for name, result in gate_results.items()
              if result["passed_internal_gate"]]
    ranked = sorted(
        passed,
        key=lambda name: (
            summaries[name]["interval_negative_log_likelihood"],
            summaries[name]["multiclass_brier_score"],
        ),
    )
    # Deliberately no automatic model selection, no serialization of a
    # deployment-ready calibrator, and no test file access.
    status = (
        "VALIDATION_ONLY_REVIEW_REQUIRED_NO_CANDIDATE_BEATS_NULL_ON_BOTH_LOSSES"
        if not ranked else
        "VALIDATION_ONLY_REVIEW_REQUIRED_CANDIDATES_CLEAR_EXPLORATORY_NULL_GATE"
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report = {
        "schema": "scania-pre-test-selection-readiness-v1",
        "status": status,
        "created_utc": stamp,
        "cohort": {
            "vehicles": len(ids),
            "class_counts": {str(i): int(counts[i]) for i in range(5)},
            "source_sha256": schema_report["source_sha256"],
        },
        "design": {
            "folds": args.folds,
            "random_state": args.random_state,
            "paired_stratified_bootstrap_replicates": args.bootstrap_replicates,
            "prevalence_baseline_fitted_only_on_held_out_fold_complement": True,
            "original_data_only": True,
            "validation_vehicles_aligned_once": True,
            "same_folds_for_all_candidates": True,
            "same_bootstrap_weights_for_all_comparisons": True,
            "original_fitted_base_models_remain_untouched": True,
            "official_test_opened": False,
            "vehicle_level_predictions_serialized": False,
        },
        "model_runs": model_runs,
        "no_feature_reference": reference_metrics,
        "candidate_metrics": summaries,
        "paired_model_comparisons": comparisons,
        "exploratory_null_baseline_gates": gate_results,
        "validation_ranked_candidates_clearing_null_gate": ranked,
        "freeze_decision": {
            "status": "BLOCKED_PENDING_COLLABORATOR_REVIEW",
            "approved_model": None,
            "approved_training_run_id": None,
            "calibration_parameters_frozen": False,
            "reason": (
                "This is validation-based exploratory selection. Require scientific "
                "review, calibrated-versus-null evidence, prevalence/rare-class audit, "
                "and an explicit versioned final model/calibrator acceptance protocol."
            ),
        },
        "official_test": {
            "opened": False,
            "execution_status": "BLOCKED_NO_SIGNED_FREEZE_OR_AUDITED_TEST_EVALUATOR",
            "test_file_read": False,
            "performance_reported": False,
            "must_be_evaluated_once_only_after_frozen_procedure": True,
        },
        "integration_readiness": {
            "status": "NOT_YET_VERIFIED_END_TO_END",
            "three_source_catalog": "Existing independent-evidence catalog; repeat provenance verification",
            "ai4i": "Separate source with separate validation and source semantics",
            "scania": "This report covers validation-only calibration selection",
            "rag": "Real approved technical corpus and retrieval relevance have not been demonstrated",
            "decision_support": "No implemented decision-support application verified",
            "dashboard": "No implemented integrated dashboard verified",
            "shared_machine_identity_across_sources": False,
            "recommendation": "Do not join separate source predictions as one physical machine event",
        },
        "limitations": [
            "The four candidate types are evaluated on the same validation cohort; multiple model selection is exploratory.",
            "The fold-fit prevalence-only reference is not a stand-in for any independent official test.",
            "Bootstrap intervals condition on fixed OOF predictions and observed class counts.",
            "Class imbalance is severe; the empirical unstratified sensitivity is separately documented in PR #88.",
            "No calibrated parameter freeze or official test evaluation is conducted here.",
            "No physical remaining useful life, industrial maintenance decision, or deployment claim is supported.",
        ],
        "runtime_seconds": round(time.perf_counter() - started, 3),
    }
    output_root = Path(args.output_root).expanduser().resolve()
    try:
        rel = output_root.relative_to(ROOT)
        subprocess.run(
            ["git", "check-ignore", "-q", "--", rel.as_posix()],
            cwd=ROOT, check=True,
        )
    except (subprocess.CalledProcessError, ValueError) as exc:
        raise SystemExit("Report output must be under Git-ignored project data/") from exc
    dest = output_root / stamp
    dest.mkdir(parents=True, exist_ok=False)
    path = dest / "scanian_pretest_selection_report.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")
    print("SCANIA_SELECTION_READINESS_REPORT", path, flush=True)
    print("STATUS", status, flush=True)
    print("NO_FEATURE_NLL", reference_metrics["interval_negative_log_likelihood"], flush=True)
    print("NO_FEATURE_BRIER", reference_metrics["multiclass_brier_score"], flush=True)
    for candidate, result in gate_results.items():
        print("CANDIDATE_GATE", candidate, result["passed_internal_gate"], flush=True)
    print("OFFICIAL_TEST", "BLOCKED", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="One-command SCANIA validation-only candidate selection and freeze gates"
    )
    parser.add_argument(
        "--data-dir",
        default=str(Path.home() / "Documents" / "2024-34-2" / "data"),
    )
    parser.add_argument(
        "--terminal-run",
        default=str(ROOT / "data/processed/scania_rul_v1/20261215T234934677787Z"),
    )
    parser.add_argument(
        "--random-run",
        default=str(ROOT / "data/processed/scania_rul_random_landmark_v1/20261216T110204006015Z"),
    )
    parser.add_argument(
        "--schema-audit-root",
        default=str(ROOT / "data/processed/scania_validation_schema_audit_v1"),
    )
    parser.add_argument("--schema-audit", default=None)
    parser.add_argument(
        "--audit", default=str(ROOT / "data/processed/scania_audit.json")
    )
    parser.add_argument(
        "--manifest",
        default=str(ROOT / "data/processed/scania_training_manifest/train_original_observation_manifest.csv"),
    )
    parser.add_argument(
        "--output-root",
        default=str(ROOT / "data/processed/scania_release_readiness_v1"),
    )
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--bootstrap-replicates", type=int, default=1000)
    parser.add_argument("--random-state", type=int, default=20261216)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
