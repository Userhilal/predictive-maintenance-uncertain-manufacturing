"""Authenticated one-landmark SCANIA TTE cohort builder.

Uses only the original train readouts, the original train_tte.csv and the
previously owner-generated observation manifest. It never reads official
validation/test partitions or writes source data.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np


EXPECTED_VEHICLES = 23_550
EXPECTED_READOUTS = 1_122_452
EXPECTED_EVENTS = 2_272
EXPECTED_PARTITIONS = {"train_fit": 18_869, "internal_holdout": 4_681}
SPLIT_SALT = "scania-v2-vehicle-internal-split-v1"
MANIFEST_FIELDS = [
    "vehicle_id",
    "time_step",
    "original_csv_row",
    "observation_index",
    "internal_vehicle_partition",
    "horizon48_outcome_status",
    "source_derived_binary_target",
]


@dataclass(frozen=True)
class LandmarkCohort:
    vehicle_ids: tuple[str, ...]
    partitions: np.ndarray
    durations: np.ndarray
    events: np.ndarray
    landmark_times: np.ndarray
    features: np.ndarray
    feature_names: tuple[str, ...]
    audit: dict


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _expected_source_hash(audit: dict, filename: str) -> str:
    try:
        value = audit["checksums"][filename]["sha256"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Missing owner-audit SHA-256 for {filename}") from exc
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError(f"Invalid owner-audit SHA-256 for {filename}")
    return value.lower()


def _expected_vehicle_partition(vehicle_id: str) -> str:
    raw = hashlib.sha256((SPLIT_SALT + "|" + vehicle_id).encode("utf-8")).digest()
    return "internal_holdout" if int.from_bytes(raw[:8], "big") % 5 == 0 else "train_fit"


def _validate_manifest_report(path: Path, *, vehicles: int, readouts: int,
                              partition_counts: dict[str, int]) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Missing existing manifest report: {path}")
    report = json.loads(path.read_text(encoding="utf-8"))
    if (
        report.get("status") != "ORIGINAL_SCANIA_V2_TRAINING_MANIFEST_CREATED"
        or report.get("source") != "https://researchdata.se/en/catalogue/dataset/2024-34/2"
        or report.get("partition_salt") != SPLIT_SALT
        or report.get("original_training_vehicles") != vehicles
        or report.get("original_training_readouts_referenced") != readouts
        or report.get("unique_source_vehicle_counts_by_partition") != partition_counts
        or report.get("original_csv_sha256_matches_owner_audit") is not True
        or report.get("original_horizon_audit_counts_match") is not True
        or report.get("model_trained") is not False
        or report.get("not_a_feature_matrix") is not True
        or report.get("source_csvs_modified") is not False
        or report.get("new_sensor_observations_generated") is not False
        or report.get("new_source_repair_events_generated") is not False
        or report.get("source_sensor_values_not_copied") is not True
        or report.get("binary_target_only_derived_from_original_followup") is not True
        or report.get("unknown_short_censored_has_blank_binary_target") is not True
    ):
        raise ValueError("Existing owner manifest report provenance/count checks failed")
    return sha256_file(path)


def _load_tte(path: Path) -> dict[str, tuple[float, int]]:
    records = {}
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        expected = {"vehicle_id", "length_of_study_time_step", "in_study_repair"}
        if set(reader.fieldnames or ()) != expected:
            raise ValueError("Unexpected train_tte.csv schema")
        for row in reader:
            vehicle = row["vehicle_id"].strip()
            if not vehicle or vehicle in records:
                raise ValueError("Blank or duplicate TTE vehicle_id")
            duration = float(row["length_of_study_time_step"])
            event = int(row["in_study_repair"])
            if not math.isfinite(duration) or duration <= 0 or event not in (0, 1):
                raise ValueError("Invalid TTE duration or event")
            records[vehicle] = (duration, event)
    return records


def load_landmark_cohort(
    data_dir: Path,
    audit_path: Path,
    manifest_path: Path,
    *,
    expected_vehicles: int | None = EXPECTED_VEHICLES,
    expected_readouts: int | None = EXPECTED_READOUTS,
    expected_events: int | None = EXPECTED_EVENTS,
    expected_partitions: dict[str, int] | None = EXPECTED_PARTITIONS,
) -> LandmarkCohort:
    """Return one last-observed-readout landmark per vehicle with TTE/censoring.

    The existing vehicle-grouped manifest is joined row-for-row with the
    original sensor CSV. Only train_fit is used for fitting; internal_holdout
    is reserved for evaluation. The official validation/test files are never
    opened.
    """
    data_dir = Path(data_dir)
    audit_path = Path(audit_path)
    manifest_path = Path(manifest_path)
    readouts_path = data_dir / "train_operational_readouts.csv"
    tte_path = data_dir / "train_tte.csv"
    for path in (readouts_path, tte_path, audit_path, manifest_path):
        if not path.is_file():
            raise FileNotFoundError(path)

    owner_audit = json.loads(audit_path.read_text(encoding="utf-8"))
    manifest_report_hash = _validate_manifest_report(
        manifest_path.parent / "manifest_report.json",
        vehicles=expected_vehicles or 23_550,
        readouts=expected_readouts or 1_122_452,
        partition_counts=expected_partitions or EXPECTED_PARTITIONS,
    )
    actual_hashes = {
        "scania_audit.json": sha256_file(audit_path),
        "train_original_observation_manifest.csv": sha256_file(manifest_path),
        "manifest_report.json": manifest_report_hash,
    }
    for path in (readouts_path, tte_path):
        expected_hash = _expected_source_hash(owner_audit, path.name)
        actual_hash = sha256_file(path)
        if actual_hash != expected_hash:
            raise ValueError(f"Owner-audit SHA-256 mismatch: {path.name}")
        actual_hashes[path.name] = actual_hash

    tte = _load_tte(tte_path)
    if expected_vehicles is not None and len(tte) != expected_vehicles:
        raise ValueError(f"Unexpected TTE vehicle count: {len(tte)}")

    last = {}
    partitions = {}
    counts = {}
    rows = 0
    feature_names = None
    with readouts_path.open("r", newline="", encoding="utf-8-sig") as raw_stream, \
            manifest_path.open("r", newline="", encoding="utf-8-sig") as manifest_stream:
        raw_reader = csv.DictReader(raw_stream)
        manifest_reader = csv.DictReader(manifest_stream)
        raw_fields = raw_reader.fieldnames or []
        if len(raw_fields) != 107 or raw_fields[:2] != ["vehicle_id", "time_step"]:
            raise ValueError("Expected vehicle_id,time_step plus 105 source sensors")
        feature_names = tuple(raw_fields[2:])
        if len(set(feature_names)) != 105:
            raise ValueError("Duplicate source sensor names")
        if manifest_reader.fieldnames != MANIFEST_FIELDS:
            raise ValueError("Unexpected original observation-manifest schema")

        for row_number, (raw, reference) in enumerate(
            zip(raw_reader, manifest_reader), start=2
        ):
            rows += 1
            vehicle = raw["vehicle_id"].strip()
            timestamp_text = raw["time_step"].strip()
            if not vehicle or not timestamp_text:
                raise ValueError(f"Blank vehicle/time at source row {row_number}")
            if (
                reference["vehicle_id"] != vehicle
                or reference["time_step"] != timestamp_text
                or reference["original_csv_row"] != str(row_number)
            ):
                raise ValueError(f"Raw/manifest alignment mismatch at row {row_number}")

            ordinal = counts.get(vehicle, 0) + 1
            if reference["observation_index"] != str(ordinal):
                raise ValueError(f"Observation ordinal mismatch for vehicle {vehicle}")
            partition = reference["internal_vehicle_partition"]
            if partition not in ("train_fit", "internal_holdout"):
                raise ValueError(f"Unexpected vehicle partition: {partition}")
            if partition != _expected_vehicle_partition(vehicle):
                raise ValueError(f"Vehicle partition disagrees with the original SHA256 split rule: {vehicle}")
            if vehicle in partitions and partitions[vehicle] != partition:
                raise ValueError(f"Vehicle crosses internal partitions: {vehicle}")

            timestamp = float(timestamp_text)
            if not math.isfinite(timestamp) or timestamp < 0:
                raise ValueError(f"Invalid time_step for vehicle {vehicle}")
            previous = last.get(vehicle)
            if previous is not None and timestamp <= previous["time"]:
                raise ValueError(f"Non-increasing time_step for vehicle {vehicle}")

            values = np.empty(105, dtype=np.float64)
            for j, name in enumerate(feature_names):
                raw_value = raw[name].strip()
                if raw_value == "":
                    values[j] = np.nan
                else:
                    value = float(raw_value)
                    if not math.isfinite(value):
                        raise ValueError(f"Non-finite sensor {name} at row {row_number}")
                    values[j] = value

            partitions[vehicle] = partition
            counts[vehicle] = ordinal
            last[vehicle] = {"time": timestamp, "features": values, "count": ordinal}

        if next(raw_reader, None) is not None or next(manifest_reader, None) is not None:
            raise ValueError("Raw and manifest row counts differ")

    if expected_readouts is not None and rows != expected_readouts:
        raise ValueError(f"Unexpected original readout count: {rows}")
    if set(last) != set(tte):
        raise ValueError("TTE and readout vehicle sets do not match")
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
    gaps = []
    for vehicle in vehicle_ids:
        endpoint, event = tte[vehicle]
        record = last[vehicle]
        remaining = endpoint - record["time"]
        if not math.isfinite(remaining) or remaining <= 0:
            raise ValueError(f"Non-positive endpoint gap for vehicle {vehicle}")
        duration_values.append(remaining)
        event_values.append(event)
        time_values.append(record["time"])
        feature_values.append(record["features"])
        partition_values.append(partitions[vehicle])
        gaps.append(remaining)

    event_count = int(np.sum(event_values))
    if expected_events is not None and event_count != expected_events:
        raise ValueError(f"Unexpected recorded-repair event count: {event_count}")

    audit = {
        "source_sha256": actual_hashes,
        "original_readouts": rows,
        "vehicles": len(vehicle_ids),
        "recorded_repair_events": event_count,
        "right_censored_vehicles": len(vehicle_ids) - event_count,
        "partition_vehicle_counts": {
            name: int(sum(value == name for value in partition_values))
            for name in ("train_fit", "internal_holdout")
        },
        "landmark": "last actual sensor readout per original training vehicle",
        "duration_definition": "length_of_study_time_step minus last observed time_step",
        "time_unit": "original anonymized SCANIA time-step units; no conversion",
        "remaining_gap_quantiles": {
            "min": float(np.min(gaps)),
            "median": float(np.median(gaps)),
            "p90": float(np.quantile(gaps, 0.90)),
            "max": float(np.max(gaps)),
        },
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
