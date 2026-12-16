"""Cross-fitted interval-censored recalibration for SCANIA Component X.

This module uses the existing fitted Cox PH and Weibull AFT models. It does
not retrain either model, open the official test partition, or modify source
data. Validation labels are used as time-to-failure intervals at 6/12/24/48
anonymized time-step boundaries.

The primary calibration candidate is an intercept-only cumulative-hazard
scale. A positive power parameter is fitted only as a sensitivity analysis.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from sklearn.model_selection import StratifiedKFold

from .survival_uncertainty_audit import _validate_training_artifacts

ROOT = Path(__file__).resolve().parents[3]
HORIZONS = np.asarray([6.0, 12.0, 24.0, 48.0], dtype=np.float64)
PUBLISHED_CLASS_COUNTS = {0: 4910, 1: 16, 2: 14, 3: 30, 4: 76}
EXPECTED_SCHEMA_STATUS = (
    "INTERVAL_CENSORED_VALIDATION_SCHEMA_CONFIRMED_PENDING_SEMANTIC_REVIEW"
)
EPS = np.finfo(np.float64).tiny


class CalibrationSupportError(ValueError):
    """Raised when a fitted baseline assigns zero probability to an observed class."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _latest_directory(root: Path, required: tuple[str, ...]) -> Path:
    candidates = [
        item for item in root.iterdir()
        if item.is_dir() and all((item / name).is_file() for name in required)
    ] if root.is_dir() else []
    if not candidates:
        raise FileNotFoundError(f"No complete run found under {root}")
    return sorted(candidates, key=lambda item: item.name)[-1]


def _latest_schema_audit(root: Path) -> Path:
    candidates = sorted(
        root.glob("*/validation_schema_audit.json"),
        key=lambda item: item.parent.name,
    ) if root.is_dir() else []
    if not candidates:
        raise FileNotFoundError(f"No validation schema audit found under {root}")
    return candidates[-1]


def _read_header(path: Path) -> list[str]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        fields = next(csv.reader(stream), None)
    if not fields or len(fields) != len(set(fields)):
        raise ValueError(f"Missing or duplicate CSV header: {path.name}")
    return fields


def _verify_schema_audit(path: Path, data_dir: Path) -> dict:
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("status") != EXPECTED_SCHEMA_STATUS:
        raise ValueError("Validation schema audit has not passed its required gate")
    if report.get("published_descriptor_counts_match") is not True:
        raise ValueError("Validation counts do not match the published descriptor")
    operational = report.get("operational", {})
    labels = report.get("labels", {})
    alignment = report.get("vehicle_alignment", {})
    if (
        operational.get("same_ordered_sensor_contract_as_train") is not True
        or operational.get("unique_vehicles") != 5046
        or operational.get("rows") != 196227
        or labels.get("has_explicit_vehicle_id") is not True
        or labels.get("duplicate_vehicle_ids") != 0
        or labels.get("blank_vehicle_ids") != 0
        or alignment.get("label_vehicle_ids_match_operational") is not True
        or alignment.get("positional_join_used") is not False
        or report.get("official_test_opened") is not False
    ):
        raise ValueError("Validation schema audit does not satisfy the calibration gate")

    hashes = report.get("source_sha256")
    expected_names = {
        "validation_operational_readouts.csv",
        "validation_labels.csv",
        "validation_specifications.csv",
    }
    if not isinstance(hashes, dict) or set(hashes) != expected_names:
        raise ValueError("Schema audit is missing one or more source hashes")
    for name, expected in hashes.items():
        path_on_disk = data_dir / name
        if not path_on_disk.is_file() or _sha256(path_on_disk) != expected:
            raise ValueError(f"Validation source hash changed after schema audit: {name}")
    return report


def _load_validation_landmarks(data_dir: Path, train_header: list[str]):
    readouts_path = data_dir / "validation_operational_readouts.csv"
    labels_path = data_dir / "validation_labels.csv"
    fields = _read_header(readouts_path)
    if (
        len(fields) != 107
        or fields[:2] != ["vehicle_id", "time_step"]
        or fields != train_header
    ):
        raise ValueError("Validation operational schema differs from training sensor contract")
    sensor_names = fields[2:]

    labels_by_vehicle: dict[str, int] = {}
    with labels_path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["vehicle_id", "class_label"]:
            raise ValueError("Unexpected validation_labels.csv schema")
        for row in reader:
            vehicle = (row["vehicle_id"] or "").strip()
            if not vehicle or vehicle in labels_by_vehicle:
                raise ValueError("Blank or duplicate validation label vehicle_id")
            try:
                label = int(row["class_label"])
            except (TypeError, ValueError) as exc:
                raise ValueError("Invalid class_label value") from exc
            if label not in PUBLISHED_CLASS_COUNTS:
                raise ValueError(f"Unexpected validation class: {label}")
            labels_by_vehicle[vehicle] = label

    latest: dict[str, tuple[float, np.ndarray]] = {}
    previous_time: dict[str, float] = {}
    with readouts_path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        for row_number, row in enumerate(reader, start=2):
            vehicle = (row["vehicle_id"] or "").strip()
            if not vehicle:
                raise ValueError(f"Blank vehicle_id at validation row {row_number}")
            try:
                timestamp = float(row["time_step"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid time_step at validation row {row_number}") from exc
            if not np.isfinite(timestamp) or timestamp < 0:
                raise ValueError(f"Non-finite/negative time_step at row {row_number}")
            prior = previous_time.get(vehicle)
            if prior is not None and timestamp <= prior:
                raise ValueError(f"Non-increasing time_step for vehicle {vehicle}")
            previous_time[vehicle] = timestamp

            values = np.empty(len(sensor_names), dtype=np.float64)
            for index, name in enumerate(sensor_names):
                raw_value = (row[name] or "").strip()
                if raw_value == "":
                    values[index] = np.nan
                else:
                    try:
                        value = float(raw_value)
                    except ValueError as exc:
                        raise ValueError(
                            f"Invalid sensor value {name} at validation row {row_number}"
                        ) from exc
                    if not np.isfinite(value):
                        raise ValueError(
                            f"Non-finite sensor value {name} at validation row {row_number}"
                        )
                    values[index] = value

            # The official protocol predicts from the last supplied readout.
            # Keep the maximum-time row explicitly; do not rely on label row order.
            if vehicle not in latest or timestamp > latest[vehicle][0]:
                latest[vehicle] = (timestamp, values)

    if set(latest) != set(labels_by_vehicle):
        raise ValueError("Validation readout and label vehicle IDs do not match exactly")
    if len(latest) != 5046:
        raise ValueError(f"Expected 5046 validation vehicles, found {len(latest)}")

    counts = {label: 0 for label in range(5)}
    for label in labels_by_vehicle.values():
        counts[label] += 1
    if counts != PUBLISHED_CLASS_COUNTS:
        raise ValueError(f"Validation class counts changed: {counts}")

    vehicle_ids = tuple(sorted(labels_by_vehicle))
    features = np.vstack([latest[vehicle][1] for vehicle in vehicle_ids])
    landmark_times = np.asarray(
        [latest[vehicle][0] for vehicle in vehicle_ids], dtype=np.float64
    )
    labels = np.asarray(
        [labels_by_vehicle[vehicle] for vehicle in vehicle_ids], dtype=np.int64
    )
    if not np.isfinite(landmark_times).all() or not np.isfinite(features[~np.isnan(features)]).all():
        raise ValueError("Validation feature extraction produced non-finite values")
    return vehicle_ids, features, landmark_times, labels, tuple(sensor_names)


def _preprocess_from_artifact(features, landmark_times, params):
    """Apply only train_fit medians, means and scales saved with the fitted model."""
    medians = np.asarray(params["sensor_medians"], dtype=np.float64)
    means = np.asarray(params["means"], dtype=np.float64)
    scales = np.asarray(params["scales"], dtype=np.float64)
    features = np.asarray(features, dtype=np.float64)
    landmark_times = np.asarray(landmark_times, dtype=np.float64)
    if (
        features.ndim != 2
        or features.shape[1] != 105
        or medians.shape != (105,)
        or means.shape != (106,)
        or scales.shape != (106,)
        or landmark_times.shape != (len(features),)
        or not np.isfinite(medians).all()
        or not np.isfinite(means).all()
        or not np.isfinite(scales).all()
        or np.any(scales <= 0)
    ):
        raise ValueError("Saved training preprocessing contract is invalid")
    missing = np.isnan(features)
    imputed = np.where(missing, medians, features)
    raw = np.column_stack((imputed, landmark_times))
    scaled = (raw - means) / scales
    matrix = np.column_stack((scaled, missing.astype(np.float64)))
    if not np.isfinite(matrix).all() or matrix.shape[1] != 211:
        raise ValueError("Validation preprocessing does not match the fitted model")
    return matrix, {
        "missing_sensor_values": int(missing.sum()),
        "validation_sensor_values": int(features.size),
        "missing_fraction": float(missing.mean()),
        "preprocessing_source": "saved train_fit medians/means/scales; no validation refit",
    }


def _load_training_models(run_dir: Path, data_dir: Path, audit_path: Path, manifest_path: Path):
    report_path = run_dir / "survival_report.json"
    model_path = run_dir / "survival_parameters.npz"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if (
        report.get("schema") != "scania-time-to-recorded-repair-v1"
        or report.get("target", {}).get("name")
        != "time_to_first_recorded_component_x_repair_or_censoring"
        or report.get("target", {}).get("physical_rul_claim") is not False
        or report.get("split", {}).get("official_validation_opened") is not False
        or report.get("split", {}).get("official_test_opened") is not False
    ):
        raise ValueError("Training report does not satisfy the original model provenance gate")
    _validate_training_artifacts(run_dir, report)

    expected_sources = report.get("cohort", {}).get("source_sha256", {})
    source_paths = {
        "train_operational_readouts.csv": data_dir / "train_operational_readouts.csv",
        "train_tte.csv": data_dir / "train_tte.csv",
        "scania_audit.json": audit_path,
        "train_original_observation_manifest.csv": manifest_path,
        "manifest_report.json": manifest_path.parent / "manifest_report.json",
    }
    verified_source_hashes = {}
    for name, source_path in source_paths.items():
        expected_hash = expected_sources.get(name)
        if not isinstance(expected_hash, str) or len(expected_hash) != 64:
            raise ValueError(f"Training report is missing source hash for {name}")
        if not source_path.is_file() or _sha256(source_path) != expected_hash:
            raise ValueError(f"Authenticated training source changed: {name}")
        verified_source_hashes[name] = expected_hash

    with np.load(model_path, allow_pickle=False) as archive:
        params = {name: archive[name].copy() for name in archive.files}
    required = {
        "sensor_medians", "means", "scales", "cox_coefficients",
        "cox_baseline_times", "cox_baseline_cumulative_hazard",
        "aft_coefficients", "aft_log_scale_intercept", "aft_shape",
        "model_feature_names",
    }
    if not required.issubset(params):
        raise ValueError("Saved survival parameter artifact is incomplete")
    if (
        params["cox_coefficients"].shape != (211,)
        or params["aft_coefficients"].shape != (211,)
        or params["model_feature_names"].shape != (211,)
        or params["cox_baseline_times"].ndim != 1
        or params["cox_baseline_cumulative_hazard"].shape != params["cox_baseline_times"].shape
        or len(params["aft_log_scale_intercept"]) != 1
        or len(params["aft_shape"]) != 1
    ):
        raise ValueError("Saved survival model dimensions do not match the training contract")
    baseline = params["cox_baseline_cumulative_hazard"]
    if (
        not np.isfinite(baseline).all()
        or np.any(baseline < 0)
        or np.any(np.diff(baseline) < -1e-12)
        or not np.isfinite(params["cox_baseline_times"]).all()
        or np.any(np.diff(params["cox_baseline_times"]) <= 0)
    ):
        raise ValueError("Saved Cox baseline cumulative hazard is invalid")
    shape = float(params["aft_shape"][0])
    if not np.isfinite(shape) or shape <= 0:
        raise ValueError("Saved Weibull shape is invalid")
    return report, params, {
        "training_report_sha256": _sha256(report_path),
        "survival_parameters_sha256": _sha256(model_path),
        "training_run_id": report.get("created_utc"),
        "verified_training_source_sha256": verified_source_hashes,
    }


def _predict_base_hazards(x, params):
    horizons = HORIZONS
    eta = np.clip(x @ params["cox_coefficients"], -50.0, 50.0)
    risk = np.exp(eta)
    indices = np.searchsorted(params["cox_baseline_times"], horizons, side="right") - 1
    baseline = np.zeros(len(horizons), dtype=np.float64)
    valid = indices >= 0
    baseline[valid] = params["cox_baseline_cumulative_hazard"][indices[valid]]
    cox_hazards = risk[:, None] * baseline[None, :]

    shape = float(params["aft_shape"][0])
    log_scale = np.clip(
        float(params["aft_log_scale_intercept"][0]) + x @ params["aft_coefficients"],
        -50.0,
        50.0,
    )
    log_hazards = shape * (np.log(horizons)[None, :] - log_scale[:, None])
    # Match WeibullAFTModel.predict_survival exactly.
    aft_hazards = np.exp(np.clip(log_hazards, -50.0, 50.0))
    for name, hazards in (("cox_ph", cox_hazards), ("weibull_aft", aft_hazards)):
        if (
            hazards.shape != (len(x), 4)
            or not np.isfinite(hazards).all()
            or np.any(hazards < 0)
            or np.any(np.diff(hazards, axis=1) < -1e-10)
        ):
            raise ValueError(f"Invalid cumulative hazards from {name}")
    return {"cox_ph": cox_hazards, "weibull_aft": aft_hazards}


def _class_probabilities(cumulative_hazards, alpha=0.0, beta=1.0):
    hazards = np.asarray(cumulative_hazards, dtype=np.float64)
    if (
        hazards.ndim != 2
        or hazards.shape[1] != 4
        or not np.isfinite(hazards).all()
        or np.any(hazards < 0)
        or np.any(np.diff(hazards, axis=1) < -1e-10)
        or not np.isfinite(alpha)
        or not np.isfinite(beta)
        or beta <= 0
    ):
        raise ValueError("Invalid cumulative hazards or calibration parameters")
    transformed = np.zeros_like(hazards)
    positive = hazards > 0
    log_values = alpha + beta * np.log(np.maximum(hazards[positive], EPS))
    transformed[positive] = np.exp(np.clip(log_values, -745.0, 700.0))
    survival = np.exp(-transformed)
    # Stable interval differences: exp(-H_left) * (1 - exp(-delta_H)).
    # Class order: >48, 24-48, 12-24, 6-12, 0-6.
    probabilities = np.column_stack((
        survival[:, 3],
        survival[:, 2] * (-np.expm1(-(transformed[:, 3] - transformed[:, 2]))),
        survival[:, 1] * (-np.expm1(-(transformed[:, 2] - transformed[:, 1]))),
        survival[:, 0] * (-np.expm1(-(transformed[:, 1] - transformed[:, 0]))),
        -np.expm1(-transformed[:, 0]),
    ))
    probabilities = np.maximum(probabilities, 0.0)
    totals = probabilities.sum(axis=1)
    if np.any(~np.isfinite(totals)) or np.any(totals <= 0):
        raise ValueError("Could not form valid interval probabilities")
    probabilities /= totals[:, None]
    return probabilities


def _check_class_support(hazards, labels):
    hazards = np.asarray(hazards, dtype=np.float64)
    structural_support = {
        0: np.isfinite(hazards[:, 3]).any(),
        1: np.any(hazards[:, 3] > hazards[:, 2]),
        2: np.any(hazards[:, 2] > hazards[:, 1]),
        3: np.any(hazards[:, 1] > hazards[:, 0]),
        4: np.any(hazards[:, 0] > 0),
    }
    for label in np.unique(labels):
        if not structural_support[int(label)]:
            raise CalibrationSupportError(
                f"Baseline cumulative hazard has no support for observed class {label}"
            )


def _fit_calibrator(hazards, labels, *, fit_slope=False):
    hazards = np.asarray(hazards, dtype=np.float64)
    labels = np.asarray(labels, dtype=np.int64)
    if labels.shape != (len(hazards),) or np.any(~np.isin(labels, np.arange(5))):
        raise ValueError("Calibration labels must be aligned classes 0..4")
    _check_class_support(hazards, labels)
    rows = np.arange(len(labels))

    def loss(parameters):
        alpha = float(parameters[0])
        beta = float(np.exp(parameters[1])) if fit_slope else 1.0
        probabilities = _class_probabilities(hazards, alpha, beta)
        return float(-np.mean(np.log(np.maximum(probabilities[rows, labels], EPS))))

    if not fit_slope:
        result = minimize_scalar(
            lambda alpha: loss((alpha,)),
            bounds=(-10.0, 10.0),
            method="bounded",
            options={"xatol": 1e-9, "maxiter": 1000},
        )
        if not result.success or not np.isfinite(result.fun):
            raise RuntimeError("Intercept-only calibration optimizer failed")
        alpha = float(result.x)
        beta = 1.0
        success = bool(result.success)
        iterations = int(result.nfev)
    else:
        result = minimize(
            loss,
            x0=np.asarray([0.0, 0.0]),
            method="L-BFGS-B",
            bounds=[(-10.0, 10.0), (-2.0, 2.0)],
            options={"maxiter": 1000, "ftol": 1e-12, "maxls": 50},
        )
        if not result.success or not np.isfinite(result.fun):
            raise RuntimeError(f"Power calibration optimizer failed: {result.message}")
        alpha = float(result.x[0])
        beta = float(np.exp(result.x[1]))
        success = bool(result.success)
        iterations = int(result.nit)
    return {
        "alpha": alpha,
        "beta": beta,
        "objective_interval_nll": float(loss((alpha, np.log(beta)))),
        "optimizer_success": success,
        "iterations": iterations,
        "boundary_hit": bool(abs(alpha) >= 9.95 or (fit_slope and abs(np.log(beta)) >= 1.95)),
        "fit_slope": bool(fit_slope),
    }


def _metrics(labels, probabilities):
    labels = np.asarray(labels, dtype=np.int64)
    probabilities = np.asarray(probabilities, dtype=np.float64)
    rows = np.arange(len(labels))
    one_hot = np.eye(5, dtype=np.float64)[labels]
    interval_nll = float(-np.mean(np.log(np.maximum(probabilities[rows, labels], EPS))))
    multiclass_brier = float(np.mean(np.sum((probabilities - one_hot) ** 2, axis=1)))
    horizon_results = {}
    survivor_classes = {
        6: (0, 1, 2, 3),
        12: (0, 1, 2),
        24: (0, 1),
        48: (0,),
    }
    for index, horizon in enumerate((6, 12, 24, 48)):
        observed_event = (labels >= (4 - index)).astype(np.float64)
        predicted_survival = probabilities[:, survivor_classes[horizon]].sum(axis=1)
        predicted_event = 1.0 - predicted_survival
        predicted_event = np.clip(predicted_event, 0.0, 1.0)
        binary_brier = float(np.mean((predicted_event - observed_event) ** 2))
        binary_nll = float(-np.mean(
            observed_event * np.log(np.maximum(predicted_event, EPS))
            + (1.0 - observed_event) * np.log(np.maximum(1.0 - predicted_event, EPS))
        ))
        horizon_results[str(horizon)] = {
            "observed_event_by_horizon": int(observed_event.sum()),
            "observed_event_rate": float(observed_event.mean()),
            "predicted_event_rate": float(predicted_event.mean()),
            "event_rate_gap_predicted_minus_observed": float(
                predicted_event.mean() - observed_event.mean()
            ),
            "binary_brier": binary_brier,
            "binary_log_loss": binary_nll,
        }
    return {
        "interval_negative_log_likelihood": interval_nll,
        "multiclass_brier_score": multiclass_brier,
        "horizon_diagnostics": horizon_results,
    }


def _stratified_bootstrap_deltas(labels, baseline, calibrated, replicates, seed):
    labels = np.asarray(labels, dtype=np.int64)
    rng = np.random.default_rng(seed)
    by_class = [np.flatnonzero(labels == label) for label in range(5)]
    if any(len(indices) == 0 for indices in by_class):
        raise ValueError("Every interval class is required for stratified bootstrap")
    delta_nll = np.empty(replicates, dtype=np.float64)
    delta_brier = np.empty(replicates, dtype=np.float64)
    for replicate in range(replicates):
        sample = np.concatenate([
            rng.choice(indices, size=len(indices), replace=True)
            for indices in by_class
        ])
        y = labels[sample]
        base = _metrics(y, baseline[sample])
        candidate = _metrics(y, calibrated[sample])
        delta_nll[replicate] = (
            candidate["interval_negative_log_likelihood"]
            - base["interval_negative_log_likelihood"]
        )
        delta_brier[replicate] = (
            candidate["multiclass_brier_score"] - base["multiclass_brier_score"]
        )
    def interval(values):
        return {
            "mean_delta_calibrated_minus_baseline": float(np.mean(values)),
            "percentile_95_ci": [
                float(np.quantile(values, 0.025)),
                float(np.quantile(values, 0.975)),
            ],
            "replicates": int(replicates),
            "resampling": "vehicle-level stratified by observed interval class; conditional on class counts",
        }
    return {
        "interval_nll": interval(delta_nll),
        "multiclass_brier": interval(delta_brier),
    }


def _crossfit(hazards, labels, folds, seed):
    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    outputs = {
        "intercept_only": np.full((len(labels), 5), np.nan, dtype=np.float64),
        "power_sensitivity": np.full((len(labels), 5), np.nan, dtype=np.float64),
    }
    power_failures = []
    fold_parameters = []
    for fold, (train_index, test_index) in enumerate(
        splitter.split(np.zeros(len(labels)), labels), start=1
    ):
        train_h = hazards[train_index]
        train_y = labels[train_index]
        test_h = hazards[test_index]
        alpha_only = _fit_calibrator(train_h, train_y, fit_slope=False)
        outputs["intercept_only"][test_index] = _class_probabilities(
            test_h, alpha_only["alpha"], 1.0
        )
        try:
            power = _fit_calibrator(train_h, train_y, fit_slope=True)
            outputs["power_sensitivity"][test_index] = _class_probabilities(
                test_h, power["alpha"], power["beta"]
            )
            power_status = power
        except (CalibrationSupportError, RuntimeError, ValueError) as exc:
            power_failures.append({"fold": fold, "error": str(exc)})
            power_status = {"status": "FIT_FAILED", "error": str(exc)}
        fold_parameters.append({
            "fold": fold,
            "fit_vehicles": int(len(train_index)),
            "held_out_vehicles": int(len(test_index)),
            "training_class_counts": {
                str(label): int(np.sum(train_y == label)) for label in range(5)
            },
            "intercept_only": alpha_only,
            "power_sensitivity": power_status,
        })
    if not np.isfinite(outputs["intercept_only"]).all():
        raise RuntimeError("Cross-fitting did not produce all intercept-only OOF values")
    if power_failures:
        outputs["power_sensitivity"] = None
    elif not np.isfinite(outputs["power_sensitivity"]).all():
        raise RuntimeError("Cross-fitting did not produce all power-sensitivity OOF values")
    return outputs, fold_parameters, power_failures


def _paired_stratified_model_bootstrap(
    labels, cox_probabilities, aft_probabilities, *, bootstrap_replicates, seed
):
    """Compare Cox PH with Weibull AFT on identical, class-stratified vehicle samples.

    Deltas are always Cox PH minus Weibull AFT. Every reported quantity is a
    loss or an absolute calibration gap, so a negative delta favours Cox PH.
    The resampling is paired: both models receive the exact same sampled rows.
    """
    labels = np.asarray(labels, dtype=np.int64)
    if (
        labels.ndim != 1
        or len(labels) < 2
        or np.any(~np.isin(labels, np.arange(5)))
    ):
        raise ValueError("Paired comparison labels must be a non-empty vector of classes 0..4")
    if not isinstance(bootstrap_replicates, (int, np.integer)) or bootstrap_replicates < 100:
        raise ValueError("Use at least 100 paired bootstrap replicates")

    def validate_probabilities(name, values):
        probabilities = np.asarray(values, dtype=np.float64)
        if (
            probabilities.shape != (len(labels), 5)
            or not np.isfinite(probabilities).all()
            or np.any(probabilities < 0.0)
            or np.any(probabilities > 1.0)
            or not np.allclose(probabilities.sum(axis=1), 1.0, rtol=0.0, atol=1e-8)
        ):
            raise ValueError(f"{name} probabilities must be finite (n, 5) rows summing to one")
        return probabilities

    cox = validate_probabilities("Cox PH", cox_probabilities)
    aft = validate_probabilities("Weibull AFT", aft_probabilities)
    by_class = [np.flatnonzero(labels == label) for label in range(5)]
    if any(len(indices) == 0 for indices in by_class):
        raise ValueError("Every interval class is required for paired stratified bootstrap")

    def metric_deltas(cox_metrics, aft_metrics):
        deltas = {
            "interval_negative_log_likelihood": (
                cox_metrics["interval_negative_log_likelihood"]
                - aft_metrics["interval_negative_log_likelihood"]
            ),
            "multiclass_brier_score": (
                cox_metrics["multiclass_brier_score"]
                - aft_metrics["multiclass_brier_score"]
            ),
        }
        for horizon in ("6", "12", "24", "48"):
            cox_h = cox_metrics["horizon_diagnostics"][horizon]
            aft_h = aft_metrics["horizon_diagnostics"][horizon]
            deltas[f"{horizon}::binary_brier"] = (
                cox_h["binary_brier"] - aft_h["binary_brier"]
            )
            deltas[f"{horizon}::binary_log_loss"] = (
                cox_h["binary_log_loss"] - aft_h["binary_log_loss"]
            )
            deltas[f"{horizon}::absolute_event_rate_gap"] = (
                abs(cox_h["event_rate_gap_predicted_minus_observed"])
                - abs(aft_h["event_rate_gap_predicted_minus_observed"])
            )
        return {name: float(value) for name, value in deltas.items()}

    point_deltas = metric_deltas(_metrics(labels, cox), _metrics(labels, aft))
    bootstrap_values = {
        name: np.empty(int(bootstrap_replicates), dtype=np.float64)
        for name in point_deltas
    }
    rng = np.random.default_rng(seed)

    for replicate in range(int(bootstrap_replicates)):
        sampled_rows = np.concatenate([
            rng.choice(indices, size=len(indices), replace=True)
            for indices in by_class
        ])
        sampled_labels = labels[sampled_rows]
        # Paired resampling: both model matrices use the same sampled row indices.
        cox_metrics = _metrics(sampled_labels, cox[sampled_rows])
        aft_metrics = _metrics(sampled_labels, aft[sampled_rows])
        replicate_deltas = metric_deltas(cox_metrics, aft_metrics)
        for name, value in replicate_deltas.items():
            bootstrap_values[name][replicate] = value

    def summarize(name):
        values = bootstrap_values[name]
        return {
            "point_estimate_cox_minus_weibull": point_deltas[name],
            "percentile_95_ci": [
                float(np.quantile(values, 0.025)),
                float(np.quantile(values, 0.975)),
            ],
            "bootstrap_fraction_delta_below_zero": float(np.mean(values < 0.0)),
            "replicates": int(bootstrap_replicates),
        }

    horizon_results = {}
    for horizon in ("6", "12", "24", "48"):
        horizon_results[horizon] = {
            metric: summarize(f"{horizon}::{metric}")
            for metric in ("binary_brier", "binary_log_loss", "absolute_event_rate_gap")
        }

    return {
        "status": "PAIRED_STRATIFIED_BOOTSTRAP_COMPLETED",
        "comparison": "Cox PH minus Weibull AFT",
        "negative_delta_favours": "Cox PH (lower loss or absolute calibration gap)",
        "positive_delta_favours": "Weibull AFT (lower loss or absolute calibration gap)",
        "bootstrap_fraction_note": (
            "Descriptive fraction of bootstrap deltas below zero; not a p-value."
        ),
        "resampling": (
            "Paired vehicle-level bootstrap, stratified by observed interval class; "
            "both models use identical sampled rows and each replicate preserves "
            "the observed class counts."
        ),
        "metrics": {
            "interval_negative_log_likelihood": summarize(
                "interval_negative_log_likelihood"
            ),
            "multiclass_brier_score": summarize("multiclass_brier_score"),
            "horizons": horizon_results,
        },
    }


def _analyse_model(name, hazards, labels, folds, seed, bootstrap_replicates, *, include_oof_predictions=False):
    baseline = _class_probabilities(hazards)
    try:
        oof, fold_parameters, power_failures = _crossfit(
            hazards, labels, folds, seed
        )
    except CalibrationSupportError as exc:
        return {
            "status": "BLOCKED_BASELINE_INTERVAL_SUPPORT",
            "reason": str(exc),
            "uncalibrated_reference_metrics": _metrics(labels, baseline),
            "calibration_fitted": False,
        }

    final_alpha = _fit_calibrator(hazards, labels, fit_slope=False)
    candidates = {}
    predictions = oof["intercept_only"]
    candidates["intercept_only"] = {
        "status": "CROSS_FITTED",
        "cross_fitted_metrics": _metrics(labels, predictions),
        "paired_stratified_bootstrap_vs_uncalibrated": _stratified_bootstrap_deltas(
            labels, baseline, predictions, bootstrap_replicates, seed + 1
        ),
        "full_validation_fit_parameters_for_future_freeze_only": final_alpha,
        "full_validation_fit_is_not_an_independent_performance_estimate": True,
    }

    if oof["power_sensitivity"] is None:
        candidates["power_sensitivity"] = {
            "status": "SENSITIVITY_FIT_FAILED",
            "fold_failures": power_failures,
            "full_validation_fit_parameters_for_future_freeze_only": None,
        }
    else:
        try:
            final_power = _fit_calibrator(hazards, labels, fit_slope=True)
            candidates["power_sensitivity"] = {
                "status": "CROSS_FITTED_SENSITIVITY",
                "cross_fitted_metrics": _metrics(labels, oof["power_sensitivity"]),
                "paired_stratified_bootstrap_vs_uncalibrated": _stratified_bootstrap_deltas(
                    labels, baseline, oof["power_sensitivity"], bootstrap_replicates, seed + 2
                ),
                "full_validation_fit_parameters_for_future_freeze_only": final_power,
                "full_validation_fit_is_not_an_independent_performance_estimate": True,
            }
        except (CalibrationSupportError, RuntimeError, ValueError) as exc:
            candidates["power_sensitivity"] = {
                "status": "SENSITIVITY_FIT_FAILED",
                "error": str(exc),
                "fold_failures": power_failures,
                "full_validation_fit_parameters_for_future_freeze_only": None,
            }
    result = {
        "status": "CALIBRATION_CANDIDATES_FITTED",
        "uncalibrated_cross_validation_reference_metrics": _metrics(labels, baseline),
        "candidates": candidates,
        "fold_parameters": fold_parameters,
        "baseline_interval_probabilities": {
            str(label): float(np.mean(baseline[:, label])) for label in range(5)
        },
    }
    if include_oof_predictions:
        # Kept in memory for the paired Cox-vs-Weibull comparison; never serialized.
        result["_oof_intercept_only_probabilities"] = predictions
    return result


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
    train_data_header = _read_header(data_dir / "train_operational_readouts.csv")
    vehicle_ids, raw_features, landmark_times, labels, sensor_names = (
        _load_validation_landmarks(data_dir, train_data_header)
    )
    if len(sensor_names) != 105:
        raise ValueError("Expected the original 105-sensor feature contract")
    expected_model_feature_names = (
        [f"sensor::{name}" for name in sensor_names]
        + ["current_age_time_step"]
        + [f"missing::{name}" for name in sensor_names]
    )
    if params["model_feature_names"].tolist() != expected_model_feature_names:
        raise ValueError("Validation sensor order differs from the saved model feature order")
    x, preprocessing_audit = _preprocess_from_artifact(raw_features, landmark_times, params)
    hazards = _predict_base_hazards(x, params)

    if args.folds < 2 or args.folds > int(np.min(np.bincount(labels))):
        raise ValueError("Fold count must be between 2 and the smallest class count")
    if args.bootstrap_replicates < 100:
        raise ValueError("Use at least 100 bootstrap replicates for the reported intervals")

    model_results = {}
    model_oof_predictions = {}
    for name, model_hazards in hazards.items():
        model_result = _analyse_model(
            name, model_hazards, labels, args.folds, args.random_state,
            args.bootstrap_replicates, include_oof_predictions=True,
        )
        model_oof_predictions[name] = model_result.pop(
            "_oof_intercept_only_probabilities", None
        )
        model_results[name] = model_result

    if all(model_oof_predictions.get(name) is not None for name in ("cox_ph", "weibull_aft")):
        paired_model_comparison = {
            "status": "PAIRED_MODEL_COMPARISON_COMPLETED",
            "comparison": "Cox PH minus Weibull AFT; lower values are better for every metric",
            "negative_delta_favours": "Cox PH",
            "positive_delta_favours": "Weibull AFT",
            "uncalibrated_reference": _paired_stratified_model_bootstrap(
                labels,
                _class_probabilities(hazards["cox_ph"]),
                _class_probabilities(hazards["weibull_aft"]),
                bootstrap_replicates=args.bootstrap_replicates,
                seed=args.random_state + 3,
            ),
            "cross_fitted_intercept_only_calibration": _paired_stratified_model_bootstrap(
                labels,
                model_oof_predictions["cox_ph"],
                model_oof_predictions["weibull_aft"],
                bootstrap_replicates=args.bootstrap_replicates,
                seed=args.random_state + 4,
            ),
            "interpretation": (
                "Compare point estimates and paired percentile intervals; do not declare "
                "a winner from the bootstrap fraction alone. Intervals are conditional "
                "on the fixed out-of-fold predictions and observed class counts."
            ),
        }
    else:
        blocked_models = [
            name for name in ("cox_ph", "weibull_aft")
            if model_oof_predictions.get(name) is None
        ]
        paired_model_comparison = {
            "status": "PAIRED_MODEL_COMPARISON_BLOCKED",
            "reason": "At least one frozen baseline could not support all observed interval classes.",
            "blocked_models": blocked_models,
        }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report = {
        "schema": "scania-interval-censored-recalibration-v1",
        "status": "INTERVAL_CENSORED_CALIBRATION_COMPLETED_PENDING_REVIEW",
        "created_utc": stamp,
        "validation_schema_audit": {
            "path": str(schema_path),
            "status": schema_report["status"],
            "source_sha256": schema_report["source_sha256"],
            "published_descriptor_counts_match": schema_report["published_descriptor_counts_match"],
        },
        "training_model": {
            "run_dir": str(run_dir),
            "run_id": artifact_audit["training_run_id"],
            "training_report_sha256": artifact_audit["training_report_sha256"],
            "survival_parameters_sha256": artifact_audit["survival_parameters_sha256"],
            "model_retrained": False,
            "preprocessing_audit": preprocessing_audit,
        },
        "cohort": {
            "vehicles": int(len(vehicle_ids)),
            "class_counts": {
                str(label): int(np.sum(labels == label)) for label in range(5)
            },
            "landmark": "maximum time_step readout per validation vehicle",
            "landmark_selection_shift": (
                "Training model was fitted on the last actual readout per training vehicle; "
                "official validation supplies a randomly selected last-as-of readout. "
                "Cross-fitted results therefore include this deployment-sampling distribution shift."
            ),
            "vehicle_ids_used_for_alignment_only": True,
        },
        "target_semantics": {
            "event": "Component X replacement or recorded repair is treated as failure in the dataset paper",
            "intervals": {
                "0": "(48, infinity)",
                "1": "(24, 48]",
                "2": "(12, 24]",
                "3": "(6, 12]",
                "4": "(0, 6]",
            },
            "horizons": [6, 12, 24, 48],
            "boundary_inclusion": (
                "Right-closed interval convention follows the preceding project audit. "
                "The paper describes the windows but does not explicitly specify endpoint "
                "inclusion; exact-boundary semantics remain an assumption to disclose."
            ),
            "time_unit": "original anonymized SCANIA time_step units; no conversion",
            "interval_likelihood": {
                "class_0": "S(48)",
                "class_1": "S(24) - S(48)",
                "class_2": "S(12) - S(24)",
                "class_3": "S(6) - S(12)",
                "class_4": "1 - S(6)",
            },
            "ipcw_required_for_interval_likelihood": False,
            "reason": "Each validation label directly identifies an interval or right-tail status; it is not an exact-time right-censored pair.",
        },
        "calibration_method": {
            "formula": "H_star(t|x) = exp(alpha) * H_base(t|x)^beta; S_star = exp(-H_star)",
            "primary": "intercept-only cumulative-hazard scale (beta=1)",
            "sensitivity": "positive power beta fitted in addition to alpha",
            "monotonicity": "beta > 0 preserves non-decreasing cumulative hazard and non-increasing survival",
            "base_model_parameters_frozen": True,
            "model_retrained": False,
            "validation_labels_used_only_for_calibration_crossfit_and_final_calibrator_fit": True,
            "official_test_opened": False,
        },
        "cross_validation": {
            "scheme": "StratifiedKFold at vehicle level; out-of-fold calibration predictions",
            "folds": int(args.folds),
            "random_state": int(args.random_state),
            "bootstrap_replicates": int(args.bootstrap_replicates),
            "bootstrap_scope": (
                "Paired vehicle-level stratified bootstrap of OOF predictions, conditional on "
                "observed class counts; does not include model-refit or fold-assignment uncertainty."
            ),
        },
        "models": model_results,
        "paired_model_comparison": paired_model_comparison,
        "limitations": [
            "The validation landmarks are randomly selected, while model fitting used each training vehicle's last actual readout; this is a material sampling/distribution shift.",
            "Only four published time-step boundaries are directly evaluated; no physical hours/days or arbitrary-horizon accuracy is inferred.",
            "The paper does not explicitly state interval endpoint inclusion; the right-closed convention is an explicit assumption.",
            "The rare interval classes 1 and 2 contain only 16 and 14 vehicles; free-slope calibration is a sensitivity analysis and may be unstable.",
            "The bootstrap intervals are conditional on observed class counts and OOF predictions; they are not full pipeline uncertainty.",
            "The final full-validation calibration parameters are candidates for a future frozen model and are not independent validation performance.",
            "No official test file is opened, and no test metric is computed.",
            "No source data is modified and no synthetic observations are created.",
            "No physical RUL, exact failure-time, or industrial-readiness claim is made.",
        ],
        "official_test_opened": False,
        "source_rows_modified": False,
        "synthetic_data_created": False,
        "model_trained": False,
        "calibration_fitted": any(
            result.get("status") == "CALIBRATION_CANDIDATES_FITTED"
            for result in model_results.values()
        ),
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
        raise SystemExit("Output root must be inside a Git-ignored path such as data/processed/") from exc
    output_dir = output_root / stamp
    output_dir.mkdir(parents=True, exist_ok=False)
    report_path = output_dir / "interval_calibration_report.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print("INTERVAL_CALIBRATION_REPORT", report_path, flush=True)
    print(json.dumps(report, indent=2), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Cross-fitted interval-censored recalibration for SCANIA survival models"
    )
    parser.add_argument(
        "--data-dir",
        default=str(Path.home() / "Documents" / "2024-34-2" / "data"),
    )
    parser.add_argument(
        "--schema-audit",
        default=None,
        help="Exact local validation_schema_audit.json; defaults to latest local audit",
    )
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
        default=str(ROOT / "data/processed/scania_training_manifest/train_original_observation_manifest.csv"),
    )
    parser.add_argument(
        "--output-root",
        default=str(ROOT / "data/processed/scania_interval_calibration_v1"),
    )
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--bootstrap-replicates", type=int, default=1000)
    parser.add_argument("--random-state", type=int, default=20261216)
    args = parser.parse_args()
    run(args)


if __name__ == "__main__":
    main()
