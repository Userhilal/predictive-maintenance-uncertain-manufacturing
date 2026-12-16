import numpy as np
import pytest

from src.prediction.scania.survival import (
    concordance_index,
    integrated_brier_score,
    kaplan_meier,
)
from src.prediction.scania.survival_uncertainty_audit import (
    _calibration_bin_gaps,
    _calibration_bin_labels,
    _calibration_gap,
    _calibration_summary,
    _fast_concordance_index,
    _ibs_from_weights,
    _ipcw_arrays,
)


def test_fast_concordance_matches_reference_with_duration_and_risk_ties():
    rng = np.random.default_rng(2026)
    durations = rng.choice(np.array([1.0, 2.0, 3.0, 4.0, 5.0]), size=180)
    events = rng.integers(0, 2, size=180, dtype=np.uint8)
    risk = rng.choice(np.array([-1.0, 0.0, 0.5, 1.0]), size=180)

    expected = concordance_index(durations, events, risk)
    actual = _fast_concordance_index(durations, events, risk)

    assert actual == pytest.approx(expected, abs=1e-12)


def test_precomputed_ipcw_ibs_matches_project_reference():
    train_t = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0])
    train_e = np.array([1, 1, 0, 1, 0, 1, 0, 1], dtype=np.uint8)
    hold_t = np.array([1.0, 2.5, 3.5, 5.0, 6.5, 9.0])
    hold_e = np.array([1, 0, 1, 1, 0, 0], dtype=np.uint8)
    horizons = np.array([1.5, 3.0, 5.0, 7.0])
    predicted = np.array([
        [0.90, 0.80, 0.65, 0.40],
        [0.95, 0.85, 0.70, 0.50],
        [0.85, 0.75, 0.55, 0.30],
        [0.80, 0.60, 0.40, 0.20],
        [0.92, 0.82, 0.62, 0.42],
        [0.98, 0.90, 0.78, 0.60],
    ])

    censor_curve = kaplan_meier(train_t, 1 - train_e)
    weights = np.zeros((len(hold_t), len(horizons)))
    outcomes = np.zeros_like(weights)
    for j, horizon in enumerate(horizons):
        result = _ipcw_arrays(hold_t, hold_e, censor_curve, float(horizon))
        if result is not None:
            weights[:, j], outcomes[:, j] = result

    actual = _ibs_from_weights(predicted, weights, outcomes, horizons)
    expected = integrated_brier_score(
        hold_t, hold_e, predicted, train_t, train_e, horizons
    )["ibs"]

    assert actual == pytest.approx(expected, abs=1e-12)


def test_ipcw_calibration_summary_reports_diagnostic_not_recalibration():
    prediction = np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.4])
    weights = np.array([1.0, 1.0, 0.0, 2.0, 1.0, 1.0])
    outcomes = np.array([1.0, 1.0, 0.0, 0.0, 1.0, 0.0])

    result = _calibration_summary(prediction, weights, outcomes, 2.0)

    assert result["status"] == "DIAGNOSTIC_ONLY_NOT_RECALIBRATED"
    assert result["rows_with_known_horizon_status"] == 5
    assert 0.0 <= result["predicted_survival_weighted_mean"] <= 1.0
    assert 0.0 <= result["ipcw_observed_survival_weighted_mean"] <= 1.0
    assert result["bins"]



def test_calibration_bin_bootstrap_keeps_fixed_bins_and_duplicate_vehicle_draws():
    prediction = np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.4])
    weights = np.array([1.0, 1.0, 0.0, 1.0, 1.0, 1.0])
    outcomes = np.array([1.0, 0.0, 0.0, 1.0, 0.0, 1.0])

    labels = _calibration_bin_labels(prediction, weights, n_bins=2)

    assert labels.tolist() == [1, 1, -1, 0, 0, 0]

    # Vehicle 5 is sampled twice, and its duplicate must count twice.
    indices = np.array([5, 5, 4, 3, 1, 0])
    gaps = _calibration_bin_gaps(
        prediction, weights, outcomes, labels, indices
    )

    assert gaps[1] == pytest.approx(-0.275)
    assert gaps[2] == pytest.approx(0.35)


def test_calibration_gap_uses_paired_resample_indices():
    cox_prediction = np.array([0.9, 0.8, 0.7, 0.6])
    aft_prediction = np.array([0.85, 0.82, 0.72, 0.62])
    weights = np.array([1.0, 1.0, 1.0, 1.0])
    outcomes = np.array([1.0, 1.0, 0.0, 0.0])
    indices = np.array([0, 0, 2, 3])

    cox_gap = _calibration_gap(
        cox_prediction, weights, outcomes, indices
    )
    aft_gap = _calibration_gap(
        aft_prediction, weights, outcomes, indices
    )

    assert (aft_gap - cox_gap) == pytest.approx(-0.015)
