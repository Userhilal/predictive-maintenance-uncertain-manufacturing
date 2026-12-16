"""Train frozen Cox/AFT candidates from one real random as-of readout per vehicle.

This is a separate sensitivity protocol to address the difference between the
terminal training landmarks and randomly selected validation landmarks.
Exactly one existing sensor row is selected per vehicle by a deterministic
hash-minimum rule. No synthetic sensor observations are created.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import __version__ as scipy_version

from .rul_data import (
    EXPECTED_EVENTS,
    EXPECTED_PARTITIONS,
    EXPECTED_READOUTS,
    EXPECTED_VEHICLES,
    MANIFEST_FIELDS,
    LandmarkCohort,
    _expected_source_hash,
    _expected_vehicle_partition,
    _load_tte,
    _validate_manifest_report,
    sha256_file,
)
from .survival import (
    fit_cox_ph,
    fit_weibull_aft,
    kaplan_meier,
)
from .train_survival import _metrics, _preprocess, _survival_from_km

ROOT = Path(__file__).resolve().parents[3]
SELECTION_METHOD = "minimum SHA-256 key over actual per-vehicle observation ordinals"


def _selection_key(seed: int, vehicle_id: str, observation_index: int) -> int:
    """Deterministic pseudo-random key; minimum gives a uniform row selection."""
    if not isinstance(seed, int) or observation_index < 1 or not vehicle_id:
        raise ValueError("seed, vehicle_id and positive observation_index are required")
    payload = f"{seed}\x1f{vehicle_id}\x1f{observation_index}".encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def _parse_sensor_values(row: dict, feature_names: tuple[str, ...], row_number: int):
    values = np.empty(len(feature_names), dtype=np.float64)
    for index, name in enumerate(feature_names):
        raw_value = (row.get(name) or "").strip()
        if raw_value == "":
            values[index] = np.nan
        else:
            try:
                value = float(raw_value)
            except ValueError as exc:
                raise ValueError(
                    f"Invalid sensor {name} at original training row {row_number}"
                ) from exc
            if not np.isfinite(value):
                raise ValueError(
                    f"Non-finite sensor {name} at original training row {row_number}"
                )
            values[index] = value
    return values


def load_random_landmark_cohort(
    data_dir: Path,
    audit_path: Path,
    manifest_path: Path,
    *,
    seed: int,
    expected_vehicles: int | None = EXPECTED_VEHICLES,
    expected_readouts: int | None = EXPECTED_READOUTS,
    expected_events: int | None = EXPECTED_EVENTS,
    expected_partitions: dict[str, int] | None = EXPECTED_PARTITIONS,
) -> LandmarkCohort:
    """Select one real readout uniformly per vehicle without materializing all rows.

    The owner manifest and original CSV are checked row-for-row. Candidate
    features are parsed only when a row improves that vehicle's hash-minimum
    selection key, keeping memory and parsing work bounded.
    """
    if not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    data_dir = Path(data_dir).expanduser().resolve()
    audit_path = Path(audit_path).expanduser().resolve()
    manifest_path = Path(manifest_path).expanduser().resolve()
    readouts_path = data_dir / "train_operational_readouts.csv"
    tte_path = data_dir / "train_tte.csv"
    for path in (readouts_path, tte_path, audit_path, manifest_path):
        if not path.is_file():
            raise FileNotFoundError(path)

    owner_audit = json.loads(audit_path.read_text(encoding="utf-8"))
    expected_vehicle_count = expected_vehicles or EXPECTED_VEHICLES
    expected_readout_count = expected_readouts or EXPECTED_READOUTS
    expected_partition_counts = expected_partitions or EXPECTED_PARTITIONS
    manifest_report_hash = _validate_manifest_report(
        manifest_path.parent / "manifest_report.json",
        vehicles=expected_vehicle_count,
        readouts=expected_readout_count,
        partition_counts=expected_partition_counts,
    )

    source_hashes = {
        "scania_audit.json": sha256_file(audit_path),
        "train_original_observation_manifest.csv": sha256_file(manifest_path),
        "manifest_report.json": manifest_report_hash,
    }
    for path in (readouts_path, tte_path):
        expected_hash = _expected_source_hash(owner_audit, path.name)
        actual_hash = sha256_file(path)
        if actual_hash != expected_hash:
            raise ValueError(f"Owner-audit SHA-256 mismatch: {path.name}")
        source_hashes[path.name] = actual_hash

    tte = _load_tte(tte_path)
    if expected_vehicles is not None and len(tte) != expected_vehicles:
        raise ValueError(f"Unexpected TTE vehicle count: {len(tte)}")

    selected = {}
    partitions = {}
    observation_counts = {}
    previous_times = {}
    rows = 0
    feature_names = None

    with readouts_path.open("r", newline="", encoding="utf-8-sig") as raw_stream, \
            manifest_path.open("r", newline="", encoding="utf-8-sig") as manifest_stream:
        raw_reader = csv.DictReader(raw_stream)
        manifest_reader = csv.DictReader(manifest_stream)
        raw_fields = raw_reader.fieldnames or []
        if len(raw_fields) != 107 or raw_fields[:2] != ["vehicle_id", "time_step"]:
            raise ValueError("Expected vehicle_id,time_step plus 105 original sensors")
        feature_names = tuple(raw_fields[2:])
        if len(set(feature_names)) != 105:
            raise ValueError("Duplicate source sensor names")
        if manifest_reader.fieldnames != MANIFEST_FIELDS:
            raise ValueError("Unexpected original observation-manifest schema")

        for row_number, (raw, reference) in enumerate(
            zip(raw_reader, manifest_reader), start=2
        ):
            rows += 1
            vehicle = (raw.get("vehicle_id") or "").strip()
            timestamp_text = (raw.get("time_step") or "").strip()
            if not vehicle or not timestamp_text or vehicle not in tte:
                raise ValueError(f"Blank or unknown vehicle/time at row {row_number}")
            if (
                reference["vehicle_id"] != vehicle
                or reference["time_step"] != timestamp_text
                or reference["original_csv_row"] != str(row_number)
            ):
                raise ValueError(f"Raw/manifest alignment mismatch at row {row_number}")

            ordinal = observation_counts.get(vehicle, 0) + 1
            if reference["observation_index"] != str(ordinal):
                raise ValueError(f"Observation ordinal mismatch for vehicle {vehicle}")
            partition = reference["internal_vehicle_partition"]
            if partition not in ("train_fit", "internal_holdout"):
                raise ValueError(f"Unexpected vehicle partition: {partition}")
            if partition != _expected_vehicle_partition(vehicle):
                raise ValueError(
                    "Vehicle partition disagrees with the original SHA256 split rule: "
                    + vehicle
                )
            if vehicle in partitions and partitions[vehicle] != partition:
                raise ValueError(f"Vehicle crosses internal partitions: {vehicle}")

            try:
                timestamp = float(timestamp_text)
            except ValueError as exc:
                raise ValueError(f"Invalid time_step at row {row_number}") from exc
            if not np.isfinite(timestamp) or timestamp < 0:
                raise ValueError(f"Non-finite/negative time_step at row {row_number}")
            previous = previous_times.get(vehicle)
            if previous is not None and timestamp <= previous:
                raise ValueError(f"Non-increasing time_step for vehicle {vehicle}")

            key = _selection_key(seed, vehicle, ordinal)
            prior = selected.get(vehicle)
            if prior is None or (key, row_number) < (prior["key"], prior["row_number"]):
                selected[vehicle] = {
                    "key": key,
                    "row_number": row_number,
                    "observation_index": ordinal,
                    "time": timestamp,
                    "features": _parse_sensor_values(raw, feature_names, row_number),
                }

            partitions[vehicle] = partition
            observation_counts[vehicle] = ordinal
            previous_times[vehicle] = timestamp

        if next(raw_reader, None) is not None or next(manifest_reader, None) is not None:
            raise ValueError("Raw and manifest row counts differ")

    if expected_readouts is not None and rows != expected_readouts:
        raise ValueError(f"Unexpected original readout count: {rows}")
    if set(selected) != set(tte):
        raise ValueError("TTE and selected readout vehicle sets do not match")
    if expected_partitions is not None:
        actual_partitions = {
            name: sum(value == name for value in partitions.values())
            for name in ("train_fit", "internal_holdout")
        }
        if actual_partitions != expected_partitions:
            raise ValueError(f"Vehicle partition counts changed: {actual_partitions}")

    vehicle_ids = tuple(sorted(tte))
    duration_values = []
    event_values = []
    time_values = []
    feature_values = []
    partition_values = []
    selected_ordinals = []
    per_vehicle_readout_counts = []
    gaps = []

    for vehicle in vehicle_ids:
        endpoint, event = tte[vehicle]
        record = selected[vehicle]
        remaining = endpoint - record["time"]
        if not np.isfinite(remaining) or remaining <= 0:
            raise ValueError(
                f"Selected actual readout is not before the endpoint for vehicle {vehicle}"
            )
        duration_values.append(remaining)
        event_values.append(event)
        time_values.append(record["time"])
        feature_values.append(record["features"])
        partition_values.append(partitions[vehicle])
        selected_ordinals.append(record["observation_index"])
        per_vehicle_readout_counts.append(observation_counts[vehicle])
        gaps.append(remaining)

    event_count = int(np.sum(event_values))
    if expected_events is not None and event_count != expected_events:
        raise ValueError(f"Unexpected recorded-repair event count: {event_count}")

    selected_ordinals = np.asarray(selected_ordinals, dtype=np.float64)
    readout_counts = np.asarray(per_vehicle_readout_counts, dtype=np.float64)
    relative_positions = selected_ordinals / readout_counts
    audit = {
        "source_sha256": source_hashes,
        "original_readouts": int(rows),
        "vehicles": int(len(vehicle_ids)),
        "recorded_repair_events": event_count,
        "right_censored_vehicles": int(len(vehicle_ids) - event_count),
        "partition_vehicle_counts": {
            name: int(sum(value == name for value in partition_values))
            for name in ("train_fit", "internal_holdout")
        },
        "landmark": "one deterministic pseudo-random actual sensor readout per training vehicle",
        "landmark_selection": {
            "method": SELECTION_METHOD,
            "seed": int(seed),
            "readouts_per_vehicle": 1,
            "selected_rows_are_original_observations": True,
            "selection_uses_tte_or_repair_labels": False,
            "selection_key": "first 64 bits of SHA-256(seed|vehicle_id|observation_index)",
        },
        "duration_definition": (
            "length_of_study_time_step minus selected actual sensor readout time_step"
        ),
        "selected_observation_index_quantiles": {
            "minimum": int(selected_ordinals.min()),
            "median": float(np.median(selected_ordinals)),
            "p90": float(np.quantile(selected_ordinals, 0.90)),
            "maximum": int(selected_ordinals.max()),
        },
        "readouts_per_vehicle_quantiles": {
            "minimum": int(readout_counts.min()),
            "median": float(np.median(readout_counts)),
            "p90": float(np.quantile(readout_counts, 0.90)),
            "maximum": int(readout_counts.max()),
        },
        "selected_relative_position_quantiles": {
            "minimum": float(relative_positions.min()),
            "median": float(np.median(relative_positions)),
            "p90": float(np.quantile(relative_positions, 0.90)),
            "maximum": float(relative_positions.max()),
        },
        "remaining_gap_quantiles": {
            "min": float(np.min(gaps)),
            "median": float(np.median(gaps)),
            "p90": float(np.quantile(gaps, 0.90)),
            "max": float(np.max(gaps)),
        },
        "time_unit": "original anonymized SCANIA time-step units; no conversion",
        "official_validation_test_opened": False,
        "source_rows_modified": False,
        "synthetic_sensor_rows_created": False,
    }
    return LandmarkCohort(
        vehicle_ids=vehicle_ids,
        partitions=np.asarray(partition_values, dtype="U32"),
        durations=np.asarray(duration_values, dtype=np.float64),
        events=np.asarray(event_values, dtype=np.uint8),
        landmark_times=np.asarray(time_values, dtype=np.float64),
        features=np.asarray(feature_values, dtype=np.float64),
        feature_names=feature_names,
        audit=audit,
    )


def run(args):
    started = time.perf_counter()
    data_dir = Path(args.data_dir).expanduser().resolve()
    audit_path = Path(args.audit).expanduser().resolve()
    manifest_path = Path(args.manifest).expanduser().resolve()
    output_root = Path(args.output_root).expanduser().resolve()

    cohort = load_random_landmark_cohort(
        data_dir,
        audit_path,
        manifest_path,
        seed=args.landmark_seed,
    )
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

    print("Authenticated random-landmark cohort:", json.dumps(cohort.audit), flush=True)
    print("Fitting Kaplan-Meier baseline...", flush=True)
    km = kaplan_meier(t_train, e_train)

    print("Fitting regularized Cox PH (Breslow ties)...", flush=True)
    cox = fit_cox_ph(
        x_train, t_train, e_train, l2=args.cox_l2, max_iter=args.max_iter
    )
    if not cox.converged:
        raise RuntimeError(f"Cox PH did not converge in {cox.iterations} iterations")

    print("Fitting regularized Weibull AFT...", flush=True)
    aft = fit_weibull_aft(
        x_train, t_train, e_train, l2=args.aft_l2, max_iter=args.max_iter
    )
    if not aft.converged:
        raise RuntimeError(f"Weibull AFT did not converge in {aft.iterations} iterations")

    horizons = np.unique(np.quantile(t_train, np.linspace(0.10, 0.80, 25)))
    horizons = horizons[np.isfinite(horizons) & (horizons > 0)]
    if len(horizons) < 2:
        raise ValueError("Insufficient distinct supported evaluation horizons")

    km_survival = np.repeat(_survival_from_km(km, horizons), len(t_hold), axis=0)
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
    cox_survival = cox.predict_survival(x_hold, horizons)
    aft_survival = aft.predict_survival(x_hold, horizons)
    cox_risk = cox.risk_score(x_hold)
    aft_median = aft.predict_quantile(x_hold, 0.50)

    results = {
        "kaplan_meier": _metrics(
            "kaplan_meier", t_hold, e_hold, np.zeros(len(t_hold)), km_survival,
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
        landmark_selection_seed=np.asarray([args.landmark_seed], dtype=np.int64),
    )

    report = {
        "schema": "scania-time-to-recorded-repair-v1",
        "status": "LOCAL_RANDOM_LANDMARK_TRAINING_COMPLETED_PENDING_REVIEW",
        "created_utc": stamp,
        "target": {
            "name": "time_to_first_recorded_component_x_repair_or_censoring",
            "duration": (
                "length_of_study_time_step minus selected actual sensor readout time_step"
            ),
            "event": "in_study_repair",
            "censoring": (
                "in_study_repair == 0 is right-censored, never a known no-failure label"
            ),
            "physical_rul_claim": False,
            "time_unit": "original anonymized SCANIA time-step units",
            "landmark": (
                "one deterministic pseudo-random actual sensor readout per training vehicle"
            ),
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
        "landmark_selection_protocol": {
            "method": SELECTION_METHOD,
            "seed": int(args.landmark_seed),
            "selection_is_per_vehicle": True,
            "selected_readout_is_an_original_sensor_row": True,
            "uses_validation_labels": False,
            "uses_test_files": False,
            "creates_synthetic_sensor_data": False,
        },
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
                "model_implied_interval": (
                    "10th to 90th parametric quantiles; NOT calibrated"
                ),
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
            "weibull_aft": (
                "Model-implied q10/q50/q90 parametric quantiles; not calibrated"
            ),
            "calibration_status": "NOT_ESTABLISHED",
        },
        "evaluation": {
            "internal_holdout_vehicles": int(hold_mask.sum()),
            "internal_holdout_events": int(e_hold.sum()),
            "internal_holdout_censored": int((1 - e_hold).sum()),
            "horizons": horizons.tolist(),
            "metrics": results,
            "no_official_validation_metrics": True,
            "no_official_test_metrics": True,
        },
        "limitations": [
            "This is time-to-recorded-repair, not validated physical remaining useful life.",
            "The random actual-readout landmark is a sensitivity design intended to better match the validation snapshot protocol.",
            "Uniform selection among observed readout rows is an explicit approximation to the paper's random last-readout protocol.",
            "Training and validation remain separate vehicle cohorts.",
            "The validation class endpoint inclusivity remains an assumption because the paper describes windows without exact boundary rules.",
            "No conversion from anonymized source time steps to hours or days is made.",
            "No official validation or test file is opened during training.",
        ],
        "runtime": {
            "python": sys.version,
            "numpy": np.__version__,
            "scipy": scipy_version,
            "seconds": round(time.perf_counter() - started, 3),
        },
        "artifacts": {
            "survival_parameters.npz": sha256_file(model_path),
            "train_survival.py": sha256_file(Path(__file__).with_name("train_survival.py")),
            "survival.py": sha256_file(Path(__file__).with_name("survival.py")),
            "rul_data.py": sha256_file(Path(__file__).with_name("rul_data.py")),
            "train_survival_random_landmark.py": sha256_file(Path(__file__)),
        },
    }
    report_path = output_dir / "survival_report.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print("RANDOM_LANDMARK_SURVIVAL_REPORT", report_path, flush=True)
    print(json.dumps(report, indent=2), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Train SCANIA survival models from one real random landmark per vehicle"
    )
    parser.add_argument(
        "--data-dir",
        default=str(Path.home() / "Documents" / "2024-34-2" / "data"),
    )
    parser.add_argument("--audit", default=str(ROOT / "data/processed/scania_audit.json"))
    parser.add_argument(
        "--manifest",
        default=str(
            ROOT
            / "data/processed/scania_training_manifest/train_original_observation_manifest.csv"
        ),
    )
    parser.add_argument(
        "--output-root",
        default=str(ROOT / "data/processed/scania_rul_random_landmark_v1"),
    )
    parser.add_argument("--landmark-seed", type=int, default=20261217)
    parser.add_argument("--cox-l2", type=float, default=0.1)
    parser.add_argument("--aft-l2", type=float, default=0.01)
    parser.add_argument("--max-iter", type=int, default=500)
    args = parser.parse_args()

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
    run(args)


if __name__ == "__main__":
    main()
