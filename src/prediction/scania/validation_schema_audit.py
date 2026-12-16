"""Read-only audit of SCANIA's official validation interval-label schema.

This module reads only the owner's validation files plus the training readout
header and owner audit. It never opens the official test partition, fits a
model, recalibrates predictions, or changes source data.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

VALIDATION_FILES = (
    "validation_operational_readouts.csv",
    "validation_labels.csv",
    "validation_specifications.csv",
)
PUBLISHED_VEHICLES = 5_046
PUBLISHED_READOUTS = 196_227
PUBLISHED_CLASS_COUNTS = {0: 4_910, 1: 16, 2: 14, 3: 30, 4: 76}
HORIZONS = (6, 12, 24, 48)
# 1 means the interval label establishes that failure occurred by the horizon.
CLASS_EVENT_BY_HORIZON = {
    0: (0, 0, 0, 0),
    1: (0, 0, 0, 1),
    2: (0, 0, 1, 1),
    3: (0, 1, 1, 1),
    4: (1, 1, 1, 1),
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_header(path: Path) -> list[str]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.reader(stream)
        header = next(reader, None)
    if not header:
        raise ValueError(f"Missing CSV header: {path.name}")
    if len(header) != len(set(header)):
        raise ValueError(f"Duplicate CSV columns: {path.name}")
    return header


def _verify_owner_hashes(data_dir: Path, audit_path: Path) -> dict:
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing owner audit: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    checksums = audit.get("checksums")
    if not isinstance(checksums, dict):
        raise ValueError("Owner audit has no checksums mapping")

    verified = {}
    for name in VALIDATION_FILES:
        path = data_dir / name
        record = checksums.get(name)
        expected = record.get("sha256") if isinstance(record, dict) else None
        if not path.is_file():
            raise FileNotFoundError(f"Missing original validation source: {path}")
        if not isinstance(expected, str) or len(expected) != 64:
            raise ValueError(f"Missing owner-audit SHA-256 for {name}")
        actual = _sha256(path)
        if actual.lower() != expected.lower():
            raise ValueError(f"Owner-audit SHA-256 mismatch: {name}")
        verified[name] = actual.lower()
    return verified


def _inspect_operational(path: Path, train_header: list[str]) -> dict:
    fields = _read_header(path)
    if len(fields) != 107 or fields[:2] != ["vehicle_id", "time_step"]:
        raise ValueError(
            "Expected validation operational schema: vehicle_id,time_step plus 105 sensors"
        )
    sensor_fields = fields[2:]
    train_sensors = train_header[2:]
    same_sensor_contract = (
        len(train_header) == 107
        and train_header[:2] == ["vehicle_id", "time_step"]
        and sensor_fields == train_sensors
    )

    row_count = 0
    vehicle_ids = set()
    previous_time = {}
    blank_vehicle_rows = 0
    invalid_time_rows = 0
    non_increasing_transitions = 0

    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            row_count += 1
            vehicle = (row.get("vehicle_id") or "").strip()
            if not vehicle:
                blank_vehicle_rows += 1
                continue
            vehicle_ids.add(vehicle)
            raw_time = (row.get("time_step") or "").strip()
            try:
                timestamp = float(raw_time)
            except (TypeError, ValueError):
                invalid_time_rows += 1
                continue
            if not math.isfinite(timestamp) or timestamp < 0:
                invalid_time_rows += 1
                continue
            prior = previous_time.get(vehicle)
            if prior is not None and timestamp <= prior:
                non_increasing_transitions += 1
            previous_time[vehicle] = timestamp

    return {
        "columns": len(fields),
        "sensor_feature_count": len(sensor_fields),
        "same_ordered_sensor_contract_as_train": bool(same_sensor_contract),
        "rows": row_count,
        "unique_vehicles": len(vehicle_ids),
        "blank_vehicle_id_rows": blank_vehicle_rows,
        "invalid_time_rows": invalid_time_rows,
        "non_increasing_time_transitions": non_increasing_transitions,
        "vehicle_ids": vehicle_ids,
    }


def _inspect_labels(path: Path) -> dict:
    fields = _read_header(path)
    has_vehicle_id = "vehicle_id" in fields
    has_class_label = "class_label" in fields
    class_counts = Counter()
    vehicle_ids = set()
    duplicate_vehicle_ids = 0
    blank_vehicle_ids = 0
    invalid_class_rows = 0
    row_count = 0

    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            row_count += 1
            if has_vehicle_id:
                vehicle = (row.get("vehicle_id") or "").strip()
                if not vehicle:
                    blank_vehicle_ids += 1
                elif vehicle in vehicle_ids:
                    duplicate_vehicle_ids += 1
                else:
                    vehicle_ids.add(vehicle)

            if has_class_label:
                raw_label = (row.get("class_label") or "").strip()
                try:
                    label = int(raw_label)
                except (TypeError, ValueError):
                    invalid_class_rows += 1
                    continue
                if label not in CLASS_EVENT_BY_HORIZON:
                    invalid_class_rows += 1
                    continue
                class_counts[label] += 1

    exact_duration_candidates = [
        name for name in fields
        if name.lower() in {
            "duration", "tte", "time_to_event", "time_to_failure",
            "time_to_repair", "length_of_study_time_step",
        }
    ]
    exact_event_candidates = [
        name for name in fields
        if name.lower() in {
            "event", "event_observed", "in_study_repair",
            "repair_event", "failure_event",
        }
    ]

    return {
        "columns": fields,
        "rows": row_count,
        "has_explicit_vehicle_id": has_vehicle_id,
        "has_class_label": has_class_label,
        "unique_vehicle_ids": len(vehicle_ids) if has_vehicle_id else None,
        "duplicate_vehicle_ids": duplicate_vehicle_ids if has_vehicle_id else None,
        "blank_vehicle_ids": blank_vehicle_ids if has_vehicle_id else None,
        "invalid_class_rows": invalid_class_rows if has_class_label else None,
        "class_label_counts": {
            str(label): int(class_counts.get(label, 0))
            for label in range(5)
        } if has_class_label else {},
        "exact_duration_column_candidates": exact_duration_candidates,
        "exact_event_indicator_column_candidates": exact_event_candidates,
        "vehicle_ids": vehicle_ids,
    }


def _boundary_event_counts(class_counts: dict[int, int]) -> dict[str, dict[str, int]]:
    result = {}
    for column, horizon in enumerate(HORIZONS):
        event_count = sum(
            count * CLASS_EVENT_BY_HORIZON[label][column]
            for label, count in class_counts.items()
        )
        total = sum(class_counts.values())
        result[str(horizon)] = {
            "event_by_horizon": int(event_count),
            "event_free_at_horizon": int(total - event_count),
            "total_labeled_vehicles": int(total),
        }
    return result


def _status(operational: dict, labels: dict, alignment: dict) -> str:
    if not operational["same_ordered_sensor_contract_as_train"]:
        return "BLOCKED_VALIDATION_SENSOR_CONTRACT_MISMATCH"
    if (
        operational["blank_vehicle_id_rows"]
        or operational["invalid_time_rows"]
        or operational["non_increasing_time_transitions"]
    ):
        return "BLOCKED_VALIDATION_OPERATIONAL_QUALITY"
    if not labels["has_class_label"] or labels["invalid_class_rows"]:
        return "BLOCKED_VALIDATION_CLASS_LABEL_SCHEMA"
    if not labels["has_explicit_vehicle_id"]:
        return "BLOCKED_NO_EXPLICIT_LABEL_VEHICLE_ID"
    if (
        labels["duplicate_vehicle_ids"]
        or labels["blank_vehicle_ids"]
        or not alignment["label_vehicle_ids_match_operational"]
    ):
        return "BLOCKED_VALIDATION_LABEL_VEHICLE_ALIGNMENT"
    return "INTERVAL_CENSORED_VALIDATION_SCHEMA_CONFIRMED_PENDING_SEMANTIC_REVIEW"


def run(args):
    data_dir = Path(args.data_dir).expanduser().resolve()
    audit_path = Path(args.audit).expanduser().resolve()
    output_root = Path(args.output_root).expanduser().resolve()

    hashes = _verify_owner_hashes(data_dir, audit_path)
    train_header = _read_header(data_dir / "train_operational_readouts.csv")
    operational = _inspect_operational(
        data_dir / "validation_operational_readouts.csv",
        train_header,
    )
    labels = _inspect_labels(data_dir / "validation_labels.csv")

    operational_ids = operational.pop("vehicle_ids")
    label_ids = labels.pop("vehicle_ids")
    alignment = {
        "label_vehicle_ids_match_operational": (
            labels["has_explicit_vehicle_id"]
            and label_ids == operational_ids
        ),
        "operational_vehicle_count": len(operational_ids),
        "label_vehicle_count": len(label_ids) if labels["has_explicit_vehicle_id"] else None,
        "label_row_count_matches_operational_vehicle_count": (
            labels["rows"] == len(operational_ids)
        ),
        "positional_join_used": False,
    }
    class_counts = {
        label: int(labels["class_label_counts"].get(str(label), 0))
        for label in range(5)
    }
    published_counts_match = (
        operational["rows"] == PUBLISHED_READOUTS
        and operational["unique_vehicles"] == PUBLISHED_VEHICLES
        and labels["rows"] == PUBLISHED_VEHICLES
        and class_counts == PUBLISHED_CLASS_COUNTS
    )

    status = _status(operational, labels, alignment)
    report = {
        "schema": "scania-validation-interval-schema-audit-v1",
        "status": status,
        "created_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"),
        "source": "owner-local SCANIA Component X version-2 validation files",
        "source_sha256": hashes,
        "source_files_read": [
            "validation_operational_readouts.csv",
            "validation_labels.csv",
            "train_operational_readouts.csv (header only)",
            "scania_audit.json",
        ],
        "validation_specifications_sha256_verified_but_contents_not_read": True,
        "published_descriptor_counts_match": bool(published_counts_match),
        "published_descriptor": {
            "operational_rows": PUBLISHED_READOUTS,
            "vehicles": PUBLISHED_VEHICLES,
            "class_label_counts": {
                str(key): value for key, value in PUBLISHED_CLASS_COUNTS.items()
            },
        },
        "operational": operational,
        "labels": labels,
        "vehicle_alignment": alignment,
        "interval_class_semantics": {
            "0": "time to failure > 48",
            "1": "24 < time to failure <= 48",
            "2": "12 < time to failure <= 24",
            "3": "6 < time to failure <= 12",
            "4": "0 < time to failure <= 6",
        },
        "boundary_event_counts": _boundary_event_counts(class_counts),
        "horizons_in_original_anonymized_time_step_units": list(HORIZONS),
        "official_test_opened": False,
        "source_rows_modified": False,
        "synthetic_data_created": False,
        "model_trained": False,
        "survival_recalibration_performed": False,
        "limitations": [
            "The validation labels are interval-censored time windows, not exact event durations or a right-censored duration/event pair.",
            "The five published classes support binary survival status only at the 6, 12, 24 and 48 time-step boundaries.",
            "No positional label-to-vehicle join is permitted; an explicit vehicle identifier and exact set alignment are required.",
            "Class counts are highly imbalanced; calibration uncertainty must be reported.",
            "This audit does not fit a recalibration transform or evaluate model performance.",
            "The official test partition is never opened.",
        ],
    }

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

    run_dir = output_root / report["created_utc"]
    run_dir.mkdir(parents=True, exist_ok=False)
    report_path = run_dir / "validation_schema_audit.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print("VALIDATION_SCHEMA_AUDIT", report_path, flush=True)
    print(json.dumps(report, indent=2), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Read-only schema and interval-label audit for SCANIA validation data"
    )
    parser.add_argument(
        "--data-dir",
        default=str(Path.home() / "Documents" / "2024-34-2" / "data"),
    )
    parser.add_argument(
        "--audit",
        default=str(ROOT / "data/processed/scania_audit.json"),
    )
    parser.add_argument(
        "--output-root",
        default=str(ROOT / "data/processed/scania_validation_schema_audit_v1"),
    )
    args = parser.parse_args()
    run(args)


if __name__ == "__main__":
    main()
