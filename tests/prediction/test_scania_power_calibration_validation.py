import numpy as np
import pytest

from src.prediction.scania.interval_calibration import _metrics
from src.prediction.scania.power_calibration_validation import (
    _fold_stability,
    _paired_stratified_prediction_bootstrap,
    _stratified_bootstrap_weights,
)


def _probabilities(labels, correct_mass):
    values = np.full(
        (len(labels), 5),
        (1.0 - correct_mass) / 4.0,
        dtype=np.float64,
    )
    values[np.arange(len(labels)), labels] = correct_mass
    return values


def test_stratified_bootstrap_weights_preserve_each_class_and_are_deterministic():
    labels = np.tile(np.arange(5), 8)

    first = _stratified_bootstrap_weights(labels, replicates=100, seed=41)
    second = _stratified_bootstrap_weights(labels, replicates=100, seed=41)

    np.testing.assert_array_equal(first, second)
    assert first.shape == (100, len(labels))
    np.testing.assert_array_equal(first.sum(axis=1), len(labels))
    for label in range(5):
        np.testing.assert_array_equal(
            first[:, labels == label].sum(axis=1),
            int(np.sum(labels == label)),
        )


def test_paired_comparison_returns_zero_deltas_for_identical_candidates():
    labels = np.tile(np.arange(5), 8)
    probabilities = _probabilities(labels, 0.65)
    weights = _stratified_bootstrap_weights(labels, replicates=100, seed=42)

    result = _paired_stratified_prediction_bootstrap(
        labels,
        probabilities,
        probabilities,
        left_name="Candidate A",
        right_name="Candidate B",
        bootstrap_weights=weights,
    )

    assert result["status"] == "PAIRED_STRATIFIED_BOOTSTRAP_COMPLETED"
    for metric in (
        result["metrics"]["interval_negative_log_likelihood"],
        result["metrics"]["multiclass_brier_score"],
    ):
        assert metric["point_estimate_left_minus_right"] == pytest.approx(0.0)
        assert metric["percentile_95_ci"] == pytest.approx([0.0, 0.0])
    for horizon in result["metrics"]["horizons"].values():
        for metric in horizon.values():
            assert metric["point_estimate_left_minus_right"] == pytest.approx(0.0)
            assert metric["percentile_95_ci"] == pytest.approx([0.0, 0.0])


def test_power_sensitivity_comparison_detects_lower_loss_than_intercept_only():
    labels = np.tile(np.arange(5), 20)
    power = _probabilities(labels, 0.80)
    intercept = _probabilities(labels, 0.40)
    weights = _stratified_bootstrap_weights(labels, replicates=100, seed=43)

    result = _paired_stratified_prediction_bootstrap(
        labels,
        power,
        intercept,
        left_name="Power sensitivity",
        right_name="Intercept-only calibration",
        bootstrap_weights=weights,
    )

    nll = result["metrics"]["interval_negative_log_likelihood"]
    brier = result["metrics"]["multiclass_brier_score"]
    assert result["comparison"] == (
        "Power sensitivity minus Intercept-only calibration"
    )
    assert result["negative_delta_favours"].startswith("Power sensitivity")
    assert nll["point_estimate_left_minus_right"] < 0
    assert nll["percentile_95_ci"][1] < 0
    assert brier["point_estimate_left_minus_right"] < 0
    assert brier["percentile_95_ci"][1] < 0


def test_vectorized_bootstrap_matches_row_resampling_reference():
    labels = np.tile(np.arange(5), 6)
    left = _probabilities(labels, 0.63)
    right = _probabilities(labels, 0.57)
    left[:, 0] = np.clip(
        left[:, 0] + np.linspace(-0.02, 0.02, len(labels)), 0.01, 0.9
    )
    left /= left.sum(axis=1, keepdims=True)
    weights = _stratified_bootstrap_weights(labels, replicates=100, seed=44)

    result = _paired_stratified_prediction_bootstrap(
        labels,
        left,
        right,
        left_name="Left",
        right_name="Right",
        bootstrap_weights=weights,
    )

    left_point = _metrics(labels, left)
    right_point = _metrics(labels, right)
    reference = {
        "interval_negative_log_likelihood": [],
        "multiclass_brier_score": [],
        "horizons": {
            horizon: {
                metric: []
                for metric in (
                    "binary_brier",
                    "binary_log_loss",
                    "absolute_event_rate_gap",
                )
            }
            for horizon in ("6", "12", "24", "48")
        },
    }
    for replicate_weights in weights:
        sampled_rows = np.repeat(np.arange(len(labels)), replicate_weights)
        left_metrics = _metrics(labels[sampled_rows], left[sampled_rows])
        right_metrics = _metrics(labels[sampled_rows], right[sampled_rows])
        for metric in ("interval_negative_log_likelihood", "multiclass_brier_score"):
            reference[metric].append(left_metrics[metric] - right_metrics[metric])
        for horizon in ("6", "12", "24", "48"):
            left_h = left_metrics["horizon_diagnostics"][horizon]
            right_h = right_metrics["horizon_diagnostics"][horizon]
            reference["horizons"][horizon]["binary_brier"].append(
                left_h["binary_brier"] - right_h["binary_brier"]
            )
            reference["horizons"][horizon]["binary_log_loss"].append(
                left_h["binary_log_loss"] - right_h["binary_log_loss"]
            )
            reference["horizons"][horizon]["absolute_event_rate_gap"].append(
                abs(left_h["event_rate_gap_predicted_minus_observed"])
                - abs(right_h["event_rate_gap_predicted_minus_observed"])
            )

    for metric in ("interval_negative_log_likelihood", "multiclass_brier_score"):
        actual = result["metrics"][metric]
        expected = np.asarray(reference[metric])
        expected_point = left_point[metric] - right_point[metric]
        assert actual["point_estimate_left_minus_right"] == pytest.approx(
            expected_point, abs=1e-12
        )
        assert actual["percentile_95_ci"] == pytest.approx(
            np.quantile(expected, [0.025, 0.975]), abs=1e-12
        )
    for horizon in ("6", "12", "24", "48"):
        left_h = left_point["horizon_diagnostics"][horizon]
        right_h = right_point["horizon_diagnostics"][horizon]
        point_deltas = {
            "binary_brier": left_h["binary_brier"] - right_h["binary_brier"],
            "binary_log_loss": left_h["binary_log_loss"] - right_h["binary_log_loss"],
            "absolute_event_rate_gap": (
                abs(left_h["event_rate_gap_predicted_minus_observed"])
                - abs(right_h["event_rate_gap_predicted_minus_observed"])
            ),
        }
        for metric in (
            "binary_brier",
            "binary_log_loss",
            "absolute_event_rate_gap",
        ):
            actual = result["metrics"]["horizons"][horizon][metric]
            expected = np.asarray(reference["horizons"][horizon][metric])
            assert actual["point_estimate_left_minus_right"] == pytest.approx(
                point_deltas[metric], abs=1e-12
            )
            assert actual["percentile_95_ci"] == pytest.approx(
                np.quantile(expected, [0.025, 0.975]), abs=1e-12
            )


def test_fold_stability_reports_boundary_hits_without_auto_acceptance():
    folds = [
        {
            "fold": 1,
            "power_sensitivity": {
                "optimizer_success": True,
                "alpha": -3.0,
                "beta": 0.4,
                "boundary_hit": False,
            },
        },
        {
            "fold": 2,
            "power_sensitivity": {
                "optimizer_success": True,
                "alpha": -4.0,
                "beta": 0.5,
                "boundary_hit": True,
            },
        },
        {
            "fold": 3,
            "power_sensitivity": {"status": "FIT_FAILED"},
        },
    ]

    result = _fold_stability(folds)

    assert result["successful_folds"] == 2
    assert result["total_folds"] == 3
    assert result["boundary_hit_folds"] == [2]
    assert result["beta"]["minimum"] == pytest.approx(0.4)
    assert result["beta"]["maximum"] == pytest.approx(0.5)
    assert "no automatic acceptance threshold" in result["interpretation"]
