import csv
import hashlib
import json

from src.prediction.scania.rul_data import load_landmark_cohort


def _sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4096), b""):
            h.update(block)
    return h.hexdigest()


def test_landmark_loader_joins_original_rows_and_keeps_censoring(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    repo_data = tmp_path / "repo-data"
    repo_data.mkdir()
    manifest_dir = repo_data / "scania_training_manifest"
    manifest_dir.mkdir()

    sensors = [f"s{i}" for i in range(105)]
    raw_path = data / "train_operational_readouts.csv"
    tte_path = data / "train_tte.csv"
    manifest_path = manifest_dir / "train_original_observation_manifest.csv"
    audit_path = repo_data / "scania_audit.json"

    with raw_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["vehicle_id", "time_step", *sensors])
        for vehicle, times in [("A", ["0.0", "1.0"]), ("C", ["0.0", "2.0"])]:
            for t in times:
                writer.writerow([vehicle, t, *([""] + [str(i) for i in range(1, 105)])])

    with tte_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["vehicle_id", "length_of_study_time_step", "in_study_repair"])
        writer.writerow(["A", "3.0", "1"])
        writer.writerow(["C", "4.0", "0"])

    with manifest_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "vehicle_id", "time_step", "original_csv_row", "observation_index",
            "internal_vehicle_partition", "horizon48_outcome_status",
            "source_derived_binary_target",
        ])
        writer.writerow(["A", "0.0", "2", "1", "train_fit", "unknown", ""])
        writer.writerow(["A", "1.0", "3", "2", "train_fit", "unknown", ""])
        writer.writerow(["C", "0.0", "4", "1", "internal_holdout", "unknown", ""])
        writer.writerow(["C", "2.0", "5", "2", "internal_holdout", "unknown", ""])

    audit_path.write_text(json.dumps({
        "checksums": {
            raw_path.name: {"sha256": _sha(raw_path)},
            tte_path.name: {"sha256": _sha(tte_path)},
        }
    }), encoding="utf-8")
    (manifest_dir / "manifest_report.json").write_text(json.dumps({
        "status": "ORIGINAL_SCANIA_V2_TRAINING_MANIFEST_CREATED",
        "source": "https://researchdata.se/en/catalogue/dataset/2024-34/2",
        "partition_salt": "scania-v2-vehicle-internal-split-v1",
        "original_training_vehicles": 2,
        "original_training_readouts_referenced": 4,
        "unique_source_vehicle_counts_by_partition": {
            "train_fit": 1, "internal_holdout": 1
        },
        "original_csv_sha256_matches_owner_audit": True,
        "original_horizon_audit_counts_match": True,
        "model_trained": False,
        "not_a_feature_matrix": True,
        "source_csvs_modified": False,
        "new_sensor_observations_generated": False,
        "new_source_repair_events_generated": False,
        "source_sensor_values_not_copied": True,
        "binary_target_only_derived_from_original_followup": True,
        "unknown_short_censored_has_blank_binary_target": True,
    }), encoding="utf-8")

    cohort = load_landmark_cohort(
        data, audit_path, manifest_path,
        expected_vehicles=2, expected_readouts=4, expected_events=1,
        expected_partitions={"train_fit": 1, "internal_holdout": 1},
    )
    assert cohort.vehicle_ids == ("A", "C")
    assert cohort.events.tolist() == [1, 0]
    assert cohort.durations.tolist() == [2.0, 2.0]
    assert cohort.landmark_times.tolist() == [1.0, 2.0]
    assert cohort.partitions.tolist() == ["train_fit", "internal_holdout"]
    assert cohort.features.shape == (2, 105)
    assert cohort.audit["official_validation_test_opened"] is False
