from src.prediction.scania.validation_schema_audit import (
    CLASS_EVENT_BY_HORIZON,
    _boundary_event_counts,
    _inspect_labels,
    _status,
)


def test_interval_classes_map_to_correct_boundary_event_status():
    assert CLASS_EVENT_BY_HORIZON == {
        0: (0, 0, 0, 0),
        1: (0, 0, 0, 1),
        2: (0, 0, 1, 1),
        3: (0, 1, 1, 1),
        4: (1, 1, 1, 1),
    }


def test_boundary_event_counts_are_derived_from_interval_classes():
    counts = _boundary_event_counts({0: 2, 1: 1, 2: 1, 3: 1, 4: 1})

    assert counts["6"]["event_by_horizon"] == 1
    assert counts["12"]["event_by_horizon"] == 2
    assert counts["24"]["event_by_horizon"] == 3
    assert counts["48"]["event_by_horizon"] == 4
    assert counts["48"]["event_free_at_horizon"] == 2


def test_labels_without_explicit_vehicle_id_are_blocked(tmp_path):
    path = tmp_path / "validation_labels.csv"
    path.write_text("class_label\n0\n4\n", encoding="utf-8")

    labels = _inspect_labels(path)
    operational = {
        "same_ordered_sensor_contract_as_train": True,
        "blank_vehicle_id_rows": 0,
        "invalid_time_rows": 0,
        "non_increasing_time_transitions": 0,
    }
    alignment = {"label_vehicle_ids_match_operational": False}

    assert labels["has_class_label"] is True
    assert labels["has_explicit_vehicle_id"] is False
    assert labels["class_label_counts"] == {
        "0": 1, "1": 0, "2": 0, "3": 0, "4": 1
    }
    assert _status(operational, labels, alignment) == (
        "BLOCKED_NO_EXPLICIT_LABEL_VEHICLE_ID"
    )


def test_labels_with_explicit_vehicle_ids_can_pass_schema_gate(tmp_path):
    path = tmp_path / "validation_labels.csv"
    path.write_text(
        "vehicle_id,class_label\nV1,0\nV2,4\n",
        encoding="utf-8",
    )

    labels = _inspect_labels(path)
    vehicle_ids = labels.pop("vehicle_ids")
    operational = {
        "same_ordered_sensor_contract_as_train": True,
        "blank_vehicle_id_rows": 0,
        "invalid_time_rows": 0,
        "non_increasing_time_transitions": 0,
    }
    alignment = {
        "label_vehicle_ids_match_operational": vehicle_ids == {"V1", "V2"}
    }

    assert _status(operational, labels, alignment) == (
        "INTERVAL_CENSORED_VALIDATION_SCHEMA_CONFIRMED_PENDING_SEMANTIC_REVIEW"
    )


def test_invalid_class_labels_are_rejected(tmp_path):
    path = tmp_path / "validation_labels.csv"
    path.write_text(
        "vehicle_id,class_label\nV1,0\nV2,5\n",
        encoding="utf-8",
    )

    labels = _inspect_labels(path)
    operational = {
        "same_ordered_sensor_contract_as_train": True,
        "blank_vehicle_id_rows": 0,
        "invalid_time_rows": 0,
        "non_increasing_time_transitions": 0,
    }
    alignment = {"label_vehicle_ids_match_operational": True}

    assert labels["invalid_class_rows"] == 1
    assert _status(operational, labels, alignment) == (
        "BLOCKED_VALIDATION_CLASS_LABEL_SCHEMA"
    )


def test_vehicle_id_set_mismatch_is_blocked():
    operational = {
        "same_ordered_sensor_contract_as_train": True,
        "blank_vehicle_id_rows": 0,
        "invalid_time_rows": 0,
        "non_increasing_time_transitions": 0,
    }
    labels = {
        "has_class_label": True,
        "invalid_class_rows": 0,
        "has_explicit_vehicle_id": True,
        "duplicate_vehicle_ids": 0,
        "blank_vehicle_ids": 0,
    }
    alignment = {"label_vehicle_ids_match_operational": False}

    assert _status(operational, labels, alignment) == (
        "BLOCKED_VALIDATION_LABEL_VEHICLE_ALIGNMENT"
    )


def test_non_increasing_validation_readout_time_is_blocked():
    operational = {
        "same_ordered_sensor_contract_as_train": True,
        "blank_vehicle_id_rows": 0,
        "invalid_time_rows": 0,
        "non_increasing_time_transitions": 1,
    }
    labels = {
        "has_class_label": True,
        "invalid_class_rows": 0,
        "has_explicit_vehicle_id": True,
        "duplicate_vehicle_ids": 0,
        "blank_vehicle_ids": 0,
    }
    alignment = {"label_vehicle_ids_match_operational": True}

    assert _status(operational, labels, alignment) == (
        "BLOCKED_VALIDATION_OPERATIONAL_QUALITY"
    )
