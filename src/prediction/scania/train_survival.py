"""Train and evaluate the SCANIA terminal-landmark time-to-recorded-repair models.

Run from the repository root with Python 3.11.9. All source inputs are local
and SHA-checked. Only the existing vehicle-grouped train_fit/internal_holdout
split is used; official validation/test files are never opened.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import __version__ as scipy_version

from .rul_data import load_landmark_cohort
from .survival import (
    concordance_index,
    fit_cox_ph,
    fit_weibull_aft,
    integrated_brier_score,
    kaplan_meier,
)


ROOT = Path(__file__).resolve().parents[3]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_json(path: Path, value: dict):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _preprocess(train_features, train_times, other_features, other_times):
    """Fit median imputation and scaling on train_fit vehicles only."""
    medians = np.nanmedian(train_features, axis=0)
    if not np.isfinite(medians).all():
        raise ValueError("A source sensor is entirely missing in train_fit")
    train_missing = np.isnan(train_features)
    other_missing = np.isnan(other_features)
    train_imputed = np.where(train_missing, medians, train_features)
    other_imputed = np.where(other_missing, medians, other_features)

    train_raw = np.column_stack((train_imputed, train_times))
    other_raw = np.column_stack((other_imputed, other_times))
    means = train_raw.mean(axis=0)
    scales = train_raw.std(axis=0)
    scales[scales <= 1e-12] = 1.0
    train_scaled = (train_raw - means) / scales
    other_scaled = (other_raw - means) / scales

    train_x = np.column_stack((train_scaled, train_missing.astype(np.float64)))
    other_x = np.column_stack((other_scaled, other_missing.astype(np.float64)))
    if not np.isfinite(train_x).all() or not np.isfinite(other_x).all():
        raise ValueError("Preprocessing produced non-finite model inputs")
    return train_x, other_x, {
        "sensor_medians": medians,
        "means": means,
        "scales": scales,
        "model_feature_count": int(train_x.shape[1]),
        "source_sensor_count": int(train_features.shape[1]),
        "missingness_indicator_count": int(train_missing.shape[1]),
        "time_step_included_as_current_age": True,
        "fit_scope": "train_fit vehicles only",
    }


def _survival_from_km(curve, horizons):
    indices = np.searchsorted(curve.times, horizons, side="right") - 1
    result = np.ones(len(horizons), dtype=np.float64)
    valid = indices >= 0
    result[valid] = curve.survival[indices[valid]]
    return np.repeat(result[None, :], 1, axis=0)


def _metrics(model_name, durations, events, risk, predicted_survival,
             train_durations, train_events, horizons):
    c_index = concordance_index(durations, events, risk)
    brier = integrated_brier_score(
        durations, events, predicted_survival,
        train_durations, train_events, horizons,
    )
    return {
        "harrell_c_index": c_index,
        "integrated_brier_score": brier["ibs"],
        "brier_supported_horizons": brier["supported_horizons"],
        "brier_scores": brier["brier_scores"],
    }


def run(args):
    started = time.perf_counter()
    data_dir = Path(args.data_dir).expanduser().resolve()
    audit_path = Path(args.audit).expanduser().resolve()
    manifest_path = Path(args.manifest).expanduser().resolve()
    output_root = Path(args.output_root).expanduser().resolve()

    cohort = load_landmark_cohort(data_dir, audit_path, manifest_path)
    train_mask = cohort.partitions == "train_fit"
    hold_mask = cohort.partitions == "internal_holdout"
    if not train_mask.any() or not hold_mask.any():
        raise ValueError("Both existing vehicle partitions must be non-empty")

    x_train, x_hold, preprocessing = _preprocess(
        cohort.features[train_mask],
        cohort.landmark_times[train_mask],
        cohort.features[hold_mask],
        cohort.landmark_times[hold_mask],
    )
    t_train, e_train = cohort.durations[train_mask], cohort.events[train_mask]
    t_hold, e_hold = cohort.durations[hold_mask], cohort.events[hold_mask]
    model_feature_names = (
        [f"sensor::{name}" for name in cohort.feature_names]
        + ["current_age_time_step"]
        + [f"missing::{name}" for name in cohort.feature_names]
    )
    if not e_train.any() or not e_hold.any():
        raise ValueError("Both partitions need recorded repair events for evaluation")

    print("Landmark cohort authenticated:", cohort.audit, flush=True)
    print("Fitting Kaplan-Meier baseline...", flush=True)
    km = kaplan_meier(t_train, e_train)

    print("Fitting regularized Cox PH (Breslow ties)...", flush=True)
    cox = fit_cox_ph(x_train, t_train, e_train, l2=args.cox_l2, max_iter=args.max_iter)
    if not cox.converged:
        raise RuntimeError(f"Cox PH did not converge in {cox.iterations} iterations")

    print("Fitting regularized Weibull AFT...", flush=True)
    aft = fit_weibull_aft(x_train, t_train, e_train, l2=args.aft_l2, max_iter=args.max_iter)
    if not aft.converged:
        raise RuntimeError(f"Weibull AFT did not converge in {aft.iterations} iterations")

    horizons = np.unique(np.quantile(t_train, np.linspace(0.10, 0.80, 25)))
    horizons = horizons[np.isfinite(horizons) & (horizons > 0)]
    if len(horizons) < 2:
        raise ValueError("Insufficient distinct supported evaluation horizons")

    km_curve = np.repeat(_survival_from_km(km, horizons), len(t_hold), axis=0)
    cox_survival = cox.predict_survival(x_hold, horizons)
    aft_survival = aft.predict_survival(x_hold, horizons)

    cox_risk = cox.risk_score(x_hold)
    aft_median = aft.predict_quantile(x_hold, 0.50)
    km_bands = []
    for horizon in horizons:
        index = int(np.searchsorted(km.times, horizon, side="right")) - 1
        if index < 0:
            lower = upper = estimate = 1.0
        else:
            estimate = float(km.survival[index])
            lower = float(km.confidence_lower[index])
            upper = float(km.confidence_upper[index])
        km_bands.append({
            "horizon": float(horizon),
            "survival": estimate,
            "greenwood_95_lower": lower,
            "greenwood_95_upper": upper,
        })
    results = {
        "kaplan_meier": _metrics(
            "kaplan_meier", t_hold, e_hold, np.zeros(len(t_hold)), km_curve,
            t_train, e_train, horizons,
        ),
        "cox_ph": _metrics(
            "cox_ph", t_hold, e_hold, cox_risk, cox_survival,
            t_train, e_train, horizons,
        ),
        "weibull_aft": _metrics(
            "weibull_aft", t_hold, e_hold, -aft_median, aft_survival,
            t_train, e_train, horizons,
        ),
    }
    q10 = aft.predict_quantile(x_hold, 0.10)
    q50 = aft.predict_quantile(x_hold, 0.50)
    q90 = aft.predict_quantile(x_hold, 0.90)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output_dir = output_root / stamp
    output_dir.mkdir(parents=True, exist_ok=False)
    model_path = output_dir / "survival_parameters.npz"
    np.savez(
        model_path,
        sensor_medians=preprocessing["sensor_medians"],
        model_feature_names=np.asarray(model_feature_names, dtype="U96"),
        means=preprocessing["means"],
        scales=preprocessing["scales"],
        cox_coefficients=cox.coefficients,
        cox_baseline_times=cox.baseline_times,
        cox_baseline_cumulative_hazard=cox.baseline_cumulative_hazard,
        aft_coefficients=aft.coefficients,
        aft_log_scale_intercept=np.asarray([aft.log_scale_intercept]),
        aft_shape=np.asarray([aft.shape]),
        km_times=km.times,
        km_survival=km.survival,
    )
    report = {
        "schema": "scania-time-to-recorded-repair-v1",
        "status": "LOCAL_TRAINING_COMPLETED_PENDING_REVIEW",
        "created_utc": stamp,
        "target": {
            "name": "time_to_first_recorded_component_x_repair_or_censoring",
            "duration": "length_of_study_time_step - last_observed_sensor_time_step",
            "event": "in_study_repair",
            "censoring": "in_study_repair == 0 is right-censored, never a known no-failure label",
            "physical_rul_claim": False,
            "time_unit": "original anonymized SCANIA time-step units",
            "landmark": "last actual sensor readout per training vehicle",
        },
        "cohort": cohort.audit,
        "split": {
            "fit": "existing train_fit vehicle partition",
            "evaluation": "existing internal_holdout vehicle partition",
            "vehicle_overlap": 0,
            "official_validation_opened": False,
            "official_test_opened": False,
        },
        "preprocessing": {
            key: value for key, value in preprocessing.items()
            if not isinstance(value, np.ndarray)
        },
        "model_feature_names": model_feature_names,
        "models": {
            "kaplan_meier": {"status": "FITTED"},
            "cox_ph": {
                "status": "FITTED",
                "ties": "Breslow",
                "l2": args.cox_l2,
                "iterations": cox.iterations,
                "converged": cox.converged,
            },
            "weibull_aft": {
                "status": "FITTED",
                "l2": args.aft_l2,
                "iterations": aft.iterations,
                "converged": aft.converged,
                "shape": aft.shape,
                "model_implied_interval": "10th to 90th parametric quantiles; NOT calibrated",
                "holdout_quantile_summary": {
                    "q10_median": float(np.median(q10)),
                    "q50_median": float(np.median(q50)),
                    "q90_median": float(np.median(q90)),
                },
            },
        },
        "uncertainty": {
            "kaplan_meier": "Greenwood pointwise 95% confidence intervals",
            "kaplan_meier_bands": km_bands,
            "weibull_aft": "Model-implied q10/q50/q90 parametric quantiles; not calibrated",
            "calibration_status": "NOT_ESTABLISHED",
        },
        "evaluation": {
            "internal_holdout_vehicles": int(hold_mask.sum()),
            "internal_holdout_events": int(e_hold.sum()),
            "internal_holdout_censored": int((1 - e_hold).sum()),
            "horizons": horizons.tolist(),
            "metrics": results,
            "no_official_test_metrics": True,
        },
        "limitations": [
            "This is time-to-recorded-repair, not validated physical remaining useful life.",
            "The last-readout landmark is retrospective; it is not a validated arbitrary-time online prediction protocol.",
            "Follow-up and observation processes may be informative; the terminal-landmark design may be selection-biased.",
            "The Weibull interval is model-implied and has not been calibrated.",
            "Internal holdout evaluation is not independent external validation.",
            "No conversion from anonymized source time steps to hours or days is made.",
            "No cross-dataset entity linkage is performed.",
        ],
        "runtime": {
            "python": sys.version,
            "numpy": np.__version__,
            "scipy": scipy_version,
            "seconds": round(time.perf_counter() - started, 3),
        },
        "artifacts": {
            "survival_parameters.npz": _sha256(model_path),
            "train_survival.py": _sha256(Path(__file__)),
            "survival.py": _sha256(Path(__file__).with_name("survival.py")),
            "rul_data.py": _sha256(Path(__file__).with_name("rul_data.py")),
        },
    }
    report_path = output_dir / "survival_report.json"
    _write_json(report_path, report)
    print("SURVIVAL_REPORT", report_path, flush=True)
    print(json.dumps(report, indent=2), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--data-dir",
        default=str(Path.home() / "Documents" / "2024-34-2" / "data"),
    )
    parser.add_argument("--audit", default=str(ROOT / "data/processed/scania_audit.json"))
    parser.add_argument(
        "--manifest",
        default=str(ROOT / "data/processed/scania_training_manifest/train_original_observation_manifest.csv"),
    )
    parser.add_argument("--output-root", default=str(ROOT / "data/processed/scania_rul_v1"))
    parser.add_argument("--cox-l2", type=float, default=0.1)
    parser.add_argument("--aft-l2", type=float, default=0.01)
    parser.add_argument("--max-iter", type=int, default=500)
    args = parser.parse_args()
    output_root = Path(args.output_root).expanduser().resolve()
    try:
        subprocess.run(
            ["git", "check-ignore", "-q", "--", output_root.relative_to(ROOT).as_posix()],
            cwd=ROOT,
            check=True,
        )
    except (subprocess.CalledProcessError, ValueError) as exc:
        raise SystemExit("Output root must be inside a Git-ignored path such as data/processed/") from exc
    run(args)


if __name__ == "__main__":
    main()
