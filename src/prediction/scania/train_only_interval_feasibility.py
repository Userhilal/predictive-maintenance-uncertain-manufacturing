"""Censor-aware feasibility of SCANIA interval targets using original TRAIN only.

No official validation or test access, no trained model, no synthetic records.
Early right-censoring is UNKNOWN, not evidence of no repair.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HORIZONS = (6.0, 12.0, 24.0, 48.0)
PARTITIONS = ("train_fit", "internal_holdout")
LANDMARK_SEED = 20261217


def horizon_outcome(durations, events, horizon):
    """1: repair by h; 0: known event-free at h; -1: short right-censor."""
    t = np.asarray(durations, dtype=np.float64)
    e = np.asarray(events)
    if t.ndim != 1 or t.shape != e.shape or not np.isfinite(t).all() or np.any(t <= 0):
        raise ValueError("Invalid positive duration arrays")
    if e.dtype.kind not in "iu" or not np.isin(e, [0, 1]).all():
        raise ValueError("Original event flags must be integer 0 or 1")
    if horizon not in HORIZONS:
        raise ValueError("Only four published horizons are supported")
    result = np.full(t.shape, -1, dtype=np.int8)
    result[t > horizon] = 0
    result[(e == 1) & (t <= horizon)] = 1
    return result


def complete_interval_label(durations, events):
    """4:(0,6], 3:(6,12], 2:(12,24], 1:(24,48], 0:>48, -1:unknown."""
    t = np.asarray(durations, dtype=np.float64)
    e = np.asarray(events)
    horizon_outcome(t, e, 48.0)
    labels = np.full(t.shape, -1, dtype=np.int8)
    labels[t > 48.0] = 0
    labels[(e == 1) & (t > 24) & (t <= 48)] = 1
    labels[(e == 1) & (t > 12) & (t <= 24)] = 2
    labels[(e == 1) & (t > 6) & (t <= 12)] = 3
    labels[(e == 1) & (t <= 6)] = 4
    return labels


def summarize(vehicle_ids, partitions, durations, events):
    """Only aggregate coverage: no vehicle IDs, features, probabilities or labels saved."""
    ids = tuple(vehicle_ids)
    if not ids or any(not isinstance(v, str) or not v.strip() for v in ids):
        raise ValueError("Original nonblank vehicle IDs required")
    if len(ids) != len(set(ids)):
        raise ValueError("Original vehicle IDs must be unique")
    p = np.asarray(partitions)
    t = np.asarray(durations, dtype=np.float64)
    e = np.asarray(events)
    if p.shape != t.shape or e.shape != t.shape or t.shape != (len(ids),):
        raise ValueError("Misaligned original vehicle cohort")
    if any(v not in PARTITIONS for v in p.tolist()):
        raise ValueError("Unexpected partition")
    if not all(np.any(p == part) for part in PARTITIONS):
        raise ValueError("Both training partitions required")
    complete = complete_interval_label(t, e)
    result = {}
    for part in (*PARTITIONS, "all_training_vehicles"):
        mask = (np.ones(len(t), dtype=bool) if part == "all_training_vehicles" else p == part)
        n = int(mask.sum())
        horizon_rows = {}
        last_events = -1
        for h in HORIZONS:
            y = horizon_outcome(t[mask], e[mask], h)
            pos = int(np.sum(y == 1))
            neg = int(np.sum(y == 0))
            unk = int(np.sum(y == -1))
            if pos < last_events or pos + neg + unk != n:
                raise ValueError("Invalid horizon aggregation")
            last_events = pos
            horizon_rows[str(int(h))] = {
                "known_repair_events": pos,
                "known_event_free": neg,
                "unknown_short_censored": unk,
                "assessable": pos + neg,
                "assessable_fraction": float((pos + neg) / n),
            }
        class_counts = {str(i): int(np.sum(complete[mask] == i)) for i in range(5)}
        unknown = int(np.sum(complete[mask] == -1))
        if sum(class_counts.values()) + unknown != n:
            raise ValueError("Invalid interval aggregation")
        result[part] = {
            "vehicles": n,
            "recorded_repair_events": int(e[mask].sum()),
            "right_censored": int(n - e[mask].sum()),
            "complete_interval_eligible": n - unknown,
            "complete_interval_unknown_short_censored": unknown,
            "interval_classes_known_only": class_counts,
            "horizons": horizon_rows,
        }
    if sum(result[p]["vehicles"] for p in PARTITIONS) != len(ids):
        raise ValueError("Original partition mismatch")
    if sum(result[p]["recorded_repair_events"] for p in PARTITIONS) != int(e.sum()):
        raise ValueError("Original repair event mismatch")
    return result


def run(args):
    from src.prediction.scania.rul_data import EXPECTED_VEHICLES, EXPECTED_EVENTS, EXPECTED_PARTITIONS
    from src.prediction.scania.train_survival_random_landmark import load_random_landmark_cohort

    if args.landmark_seed != LANDMARK_SEED:
        raise ValueError("Training random-landmark seed is fixed")
    root = Path(args.output_root).expanduser().resolve()
    processed = (ROOT / "data" / "processed").resolve()
    if not root.is_relative_to(processed) or root == processed:
        raise ValueError("Output must stay under ignored data/processed subdirectory")
    try:
        subprocess.run(
            ["git", "check-ignore", "-q", "--", root.relative_to(ROOT).as_posix()],
            cwd=ROOT, check=True,
        )
    except subprocess.CalledProcessError as exc:
        raise ValueError("Output is not Git-ignored") from exc

    cohort = load_random_landmark_cohort(
        Path(args.data_dir), Path(args.audit), Path(args.manifest),
        seed=LANDMARK_SEED,
    )
    partitions = summarize(cohort.vehicle_ids, cohort.partitions, cohort.durations, cohort.events)
    all_rows = partitions["all_training_vehicles"]
    selected = cohort.audit.get("landmark_selection", {})
    if (
        all_rows["vehicles"] != EXPECTED_VEHICLES
        or all_rows["recorded_repair_events"] != EXPECTED_EVENTS
        or {p: partitions[p]["vehicles"] for p in PARTITIONS} != EXPECTED_PARTITIONS
        or selected.get("selected_rows_are_original_observations") is not True
        or selected.get("selection_uses_tte_or_repair_labels") is not False
        or cohort.audit.get("official_validation_test_opened") is not False
    ):
        raise ValueError("Original training provenance and partition gate failed")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report = {
        "schema": "scania-train-only-interval-eligibility-v1",
        "status": "TRAIN_ONLY_INTERVAL_ELIGIBILITY_AUDITED_RESEARCH_ONLY",
        "created_utc": stamp,
        "source_sha256": cohort.audit["source_sha256"],
        "original_training_landmark_seed": LANDMARK_SEED,
        "partitions": partitions,
        "right_closed_class_mapping": {
            "0": "(48,infinity)", "1": "(24,48]", "2": "(12,24]",
            "3": "(6,12]", "4": "(0,6]",
        },
        "scientific_limits": [
            "Recorded Component X repair proxy, not physical RUL.",
            "Short right-censoring cannot be assigned negative outcome.",
            "Complete-case selection can be biased by informative censoring.",
            "Censor-aware train-only modeling is a separate future study.",
            "The earlier failed official-validation NLL/Brier gate is unchanged.",
            "Original training sampling may not exactly match provider as-of sampling.",
        ],
        "safety": {
            "original_training_sources_authenticated": True,
            "original_sensor_rows_only": True,
            "official_validation_opened": False,
            "official_test_opened": False,
            "synthetic_observations_created": False,
            "individual_vehicle_labels_exported": False,
            "raw_sensor_values_exported": False,
            "model_trained": False,
            "model_frozen": False,
            "official_test_evaluated": False,
        },
    }
    dest = root / stamp
    dest.mkdir(parents=True, exist_ok=False)
    outfile = dest / "train_only_interval_feasibility_report.json"
    outfile.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("SCANIA_TRAIN_ONLY_FEASIBILITY_REPORT", outfile, flush=True)
    for part in PARTITIONS:
        row = partitions[part]
        print("PARTITION", part, "VEHICLES", row["vehicles"],
              "COMPLETE_LABELS", row["complete_interval_eligible"],
              "UNKNOWN_SHORT_CENSORED", row["complete_interval_unknown_short_censored"], flush=True)
    print("OFFICIAL_VALIDATION_TEST_UNOPENED", True, flush=True)
    print("NO_MODEL_FITTED", True, flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default=str(Path.home() / "Documents" / "2024-34-2" / "data"))
    parser.add_argument("--audit", default=str(ROOT / "data/processed/scania_audit.json"))
    parser.add_argument("--manifest", default=str(ROOT / "data/processed/scania_training_manifest/train_original_observation_manifest.csv"))
    parser.add_argument("--landmark-seed", type=int, default=LANDMARK_SEED)
    parser.add_argument("--output-root", default=str(ROOT / "data/processed/scania_train_only_interval_feasibility_v1"))
    run(parser.parse_args())


if __name__ == "__main__":
    main()
