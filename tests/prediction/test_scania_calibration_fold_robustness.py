import numpy as np
import pytest

from src.prediction.scania.calibration_fold_robustness import (
    _difference,
    _fold_stability,
    _metric_set,
    _summarize_metric_sets,
    _summary,
    _validate_inputs,
)


def _metrics(nll, brier, gaps):
    return {
        "interval_negative_log_likelihood": nll,
        "multiclass_brier_score": brier,
        "horizon_diagnostics": {
            horizon: {
                "binary_brier": 0.01 + index * 0.001,
                "binary_log_loss": 0.1 + index * 0.01,
                "event_rate_gap_predicted_minus_observed": gap,
            }
            for index, (horizon, gap) in enumerate(
                zip(("6", "12", "24", "48"), gaps)
            )
        },
    }


def _metric_values(nll, brier, gap):
    return {
        "interval_negative_log_likelihood": nll,
        "multiclass_brier_score": brier,
        "horizons": {
            horizon: {
                "binary_brier": 0.01,
                "binary_log_loss": 0.1,
                "absolute_event_rate_gap": gap,
            }
            for horizon in ("6", "12", "24", "48")
        },
    }


def test_summary_reports_repeat_dispersion_and_sign_counts():
    result = _summary([-0.2, -0.1, 0.0, 0.1])

    assert result["count"] == 4
    assert result["mean"] == pytest.approx(-0.05)
    assert result["median"] == pytest.approx(-0.05)
    assert result["minimum"] == pytest.approx(-0.2)
    assert result["maximum"] == pytest.approx(0.1)
    assert result["negative_count"] == 2
    assert result["positive_count"] == 1
    assert result["zero_count"] == 1


def test_metric_set_uses_absolute_event_rate_gap():
    result = _metric_set(_metrics(0.2, 0.03, [-0.01, 0.02, -0.03, 0.04]))

    assert result["interval_negative_log_likelihood"] == pytest.approx(0.2)
    assert result["multiclass_brier_score"] == pytest.approx(0.03)
    assert result["horizons"]["6"]["absolute_event_rate_gap"] == pytest.approx(0.01)
    assert result["horizons"]["48"]["absolute_event_rate_gap"] == pytest.approx(0.04)


def test_difference_is_left_minus_right_for_every_loss_and_absolute_gap():
    left = _metric_values(0.15, 0.04, 0.01)
    right = _metric_values(0.20, 0.05, 0.03)

    result = _difference(left, right)

    assert result["interval_negative_log_likelihood"] == pytest.approx(-0.05)
    assert result["multiclass_brier_score"] == pytest.approx(-0.01)
    assert result["horizons"]["24"]["absolute_event_rate_gap"] == pytest.approx(-0.02)


def test_summarize_metric_sets_aggregates_repeated_crossfit_results():
    first = _metric_values(0.10, 0.03, 0.01)
    second = _metric_values(0.20, 0.05, 0.03)

    result = _summarize_metric_sets([first, second])

    assert result["status"] == "SUMMARIZED_ACROSS_REPEATS"
    assert result["interval_negative_log_likelihood"]["mean"] == pytest.approx(0.15)
    assert result["interval_negative_log_likelihood"]["minimum"] == pytest.approx(0.10)
    assert result["horizons"]["6"]["absolute_event_rate_gap"]["maximum"] == pytest.approx(0.03)


def test_fold_stability_combines_repeats_and_keeps_failures_visible():
    records = [
        {
            "repeat": 1,
            "fold_parameters": [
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
            ],
        },
        {
            "repeat": 2,
            "fold_parameters": [
                {
                    "fold": 1,
                    "power_sensitivity": {
                        "status": "FIT_FAILED",
                        "error": "optimizer failed",
                    },
                }
            ],
        },
    ]

    result = _fold_stability(records)

    assert result["successful_folds"] == 2
    assert result["total_folds"] == 3
    assert result["boundary_hit_folds"] == [{"repeat": 1, "fold": 2}]
    assert result["failed_folds"] == [
        {"repeat": 2, "fold": 1, "reason": "optimizer failed"}
    ]
    assert result["beta"]["minimum"] == pytest.approx(0.4)
    assert result["beta"]["maximum"] == pytest.approx(0.5)


def test_validate_inputs_requires_all_five_classes_and_valid_repeat_count():
    labels = np.repeat(np.arange(5), 10)

    counts = _validate_inputs(labels, folds=5, repeats=5)

    np.testing.assert_array_equal(counts, np.full(5, 10))
    with pytest.raises(ValueError, match="All five interval classes"):
        _validate_inputs(labels[labels != 2], folds=5, repeats=5)
    with pytest.raises(ValueError, match="between 2 and 20"):
        _validate_inputs(labels, folds=5, repeats=21)
    with pytest.raises(ValueError, match="smallest class count"):
        _validate_inputs(labels, folds=11, repeats=5)
