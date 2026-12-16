"""Data-free contract tests: example arrays are NOT source observations."""
import json

import numpy as np
import pytest

from src.prediction.scania.train_only_interval_feasibility import (
    HORIZONS, PARTITIONS, complete_interval_label, horizon_outcome, summarize,
)


def test_published_horizons_and_train_partitions_fixed():
    assert HORIZONS == (6., 12., 24., 48.)
    assert PARTITIONS == ("train_fit", "internal_holdout")


def test_right_closed_event_boundaries():
    t = np.array([6., 12., 24., 48., 49.])
    e = np.ones(5, dtype=np.uint8)
    assert complete_interval_label(t, e).tolist() == [4, 3, 2, 1, 0]
    assert horizon_outcome(t, e, 6.).tolist() == [1, 0, 0, 0, 0]
    assert horizon_outcome(t, e, 48.).tolist() == [1, 1, 1, 1, 0]


def test_short_right_censoring_never_becomes_negative():
    t = np.array([3., 6., 10., 12., 24., 48., 49.])
    e = np.zeros(len(t), dtype=np.uint8)
    assert horizon_outcome(t, e, 6.).tolist() == [-1, -1, 0, 0, 0, 0, 0]
    assert horizon_outcome(t, e, 12.).tolist() == [-1, -1, -1, -1, 0, 0, 0]
    assert horizon_outcome(t, e, 48.).tolist() == [-1, -1, -1, -1, -1, -1, 0]
    assert complete_interval_label(t, e).tolist() == [-1] * 6 + [0]


def test_event_after_horizon_is_negative_then_positive():
    e = np.array([1], dtype=np.uint8)
    assert horizon_outcome([24.], e, 12.).tolist() == [0]
    assert horizon_outcome([24.], e, 24.).tolist() == [1]


def test_aggregate_split_only_and_no_vehicle_id_export():
    ids = ["unit-a", "unit-b", "unit-c", "unit-d", "unit-e", "unit-f"]
    p = ["train_fit"] * 3 + ["internal_holdout"] * 3
    t = [6., 12., 48., 4., 49., 7.]
    e = np.array([1, 0, 1, 0, 0, 1], dtype=np.uint8)
    report = summarize(ids, p, t, e)
    assert report["train_fit"]["recorded_repair_events"] == 2
    assert report["train_fit"]["complete_interval_unknown_short_censored"] == 1
    assert report["internal_holdout"]["complete_interval_eligible"] == 2
    assert report["all_training_vehicles"]["vehicles"] == 6
    assert report["all_training_vehicles"]["horizons"]["48"]["unknown_short_censored"] == 2
    assert all(id_ not in json.dumps(report) for id_ in ids)


def test_duplicate_vehicle_ids_rejected():
    with pytest.raises(ValueError, match="unique"):
        summarize(["A", "A"], ["train_fit", "internal_holdout"], [3., 50.],
                  np.array([1, 0], dtype=np.uint8))


def test_nonbinary_events_and_cross_partitions_rejected():
    with pytest.raises(ValueError, match="integer 0 or 1"):
        summarize(["A", "B"], ["train_fit", "internal_holdout"], [3., 50.],
                  np.array([2, 0], dtype=np.int32))
    with pytest.raises(ValueError, match="partition"):
        summarize(["A", "B"], ["train_fit", "test"], [3., 50.],
                  np.array([1, 0], dtype=np.uint8))


def test_invalid_horizon_and_nonfinite_duration_rejected():
    with pytest.raises(ValueError, match="four published"):
        horizon_outcome([8.], np.array([1], dtype=np.uint8), 7.)
    with pytest.raises(ValueError, match="positive duration"):
        horizon_outcome([np.nan], np.array([0], dtype=np.uint8), 6.)
    with pytest.raises(ValueError, match="positive duration"):
        summarize(["A", "B"], ["train_fit", "internal_holdout"], [-1., 50.],
                  np.array([1, 0], dtype=np.uint8))
