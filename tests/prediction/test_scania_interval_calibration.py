import numpy as np
import pytest

from src.prediction.scania.interval_calibration import (
    CalibrationSupportError,
    _class_probabilities,
    _crossfit,
    _fit_calibrator,
    _metrics,
    _preprocess_from_artifact,
    _paired_stratified_model_bootstrap,
)


def _positive_hazards(rows=25):
    scale = np.linspace(0.6, 1.8, rows)
    base = np.asarray([0.08, 0.16, 0.31, 0.62])
    return scale[:, None] * base[None, :]


def test_interval_probabilities_are_valid_and_sum_to_one():
    hazards = np.asarray([
        [0.1, 0.2, 0.4, 0.8],
        [0.2, 0.4, 0.8, 1.6],
    ])
    probabilities = _class_probabilities(hazards)

    assert probabilities.shape == (2, 5)
    assert np.all(probabilities >= 0)
    assert np.all(probabilities <= 1)
    np.testing.assert_allclose(probabilities.sum(axis=1), 1.0, atol=1e-12)


def test_positive_power_preserves_survival_curve_monotonicity():
    hazards = _positive_hazards(rows=4)
    probabilities = _class_probabilities(hazards, alpha=0.3, beta=1.7)
    survival = np.column_stack((
        probabilities[:, 0] + probabilities[:, 1] + probabilities[:, 2] + probabilities[:, 3],
        probabilities[:, 0] + probabilities[:, 1] + probabilities[:, 2],
        probabilities[:, 0] + probabilities[:, 1],
        probabilities[:, 0],
    ))

    assert np.all(np.diff(survival, axis=1) <= 1e-12)


def test_intercept_only_calibrator_returns_beta_one_and_finite_objective():
    hazards = _positive_hazards(rows=50)
    labels = np.tile(np.arange(5), 10)
    fitted = _fit_calibrator(hazards, labels, fit_slope=False)

    assert fitted["optimizer_success"] is True
    assert fitted["beta"] == 1.0
    assert np.isfinite(fitted["alpha"])
    assert np.isfinite(fitted["objective_interval_nll"])


def test_power_sensitivity_has_strictly_positive_beta():
    hazards = _positive_hazards(rows=50)
    labels = np.tile(np.arange(5), 10)
    fitted = _fit_calibrator(hazards, labels, fit_slope=True)

    assert fitted["optimizer_success"] is True
    assert fitted["beta"] > 0
    assert np.isfinite(fitted["objective_interval_nll"])


def test_calibration_refuses_observed_class_without_baseline_support():
    hazards = np.asarray([
        [0.0, 0.1, 0.2, 0.3],
        [0.0, 0.2, 0.4, 0.6],
        [0.0, 0.3, 0.6, 0.9],
        [0.0, 0.4, 0.8, 1.2],
        [0.0, 0.5, 1.0, 1.5],
    ])
    labels = np.asarray([4, 3, 2, 1, 0])

    with pytest.raises(CalibrationSupportError, match="no support for observed class 4"):
        _fit_calibrator(hazards, labels)


def test_metrics_derive_the_four_boundary_event_counts():
    labels = np.asarray([0, 0, 1, 2, 3, 4])
    probabilities = np.full((6, 5), 0.2)
    metrics = _metrics(labels, probabilities)

    expected = {"6": 1, "12": 2, "24": 3, "48": 4}
    actual = {
        horizon: values["observed_event_by_horizon"]
        for horizon, values in metrics["horizon_diagnostics"].items()
    }
    assert actual == expected


def test_preprocessing_uses_saved_training_statistics_and_missing_indicators():
    features = np.zeros((2, 105), dtype=np.float64)
    features[0, 0] = np.nan
    times = np.asarray([10.0, 20.0])
    params = {
        "sensor_medians": np.zeros(105),
        "means": np.zeros(106),
        "scales": np.ones(106),
    }

    matrix, audit = _preprocess_from_artifact(features, times, params)

    assert matrix.shape == (2, 211)
    assert matrix[0, 105] == 10.0
    assert matrix[0, 106] == 1.0
    assert audit["missing_sensor_values"] == 1
    assert audit["preprocessing_source"].startswith("saved train_fit")


def test_crossfit_returns_complete_out_of_fold_probabilities():
    labels = np.tile(np.arange(5), 5)
    hazards = _positive_hazards(rows=len(labels))
    outputs, folds, power_failures = _crossfit(
        hazards, labels, folds=5, seed=20261216
    )

    assert len(folds) == 5
    assert power_failures == []
    for probabilities in outputs.values():
        assert probabilities.shape == (len(labels), 5)
        assert np.isfinite(probabilities).all()
        np.testing.assert_allclose(probabilities.sum(axis=1), 1.0, atol=1e-10)


def test_base_hazards_match_the_frozen_survival_model_predictors():
    from src.prediction.scania.interval_calibration import _predict_base_hazards
    from src.prediction.scania.survival import CoxPHModel, WeibullAFTModel

    rng = np.random.default_rng(17)
    x = rng.normal(size=(8, 211))
    horizons = np.asarray([6.0, 12.0, 24.0, 48.0])
    cox_coefficients = rng.normal(0.0, 0.01, size=211)
    aft_coefficients = rng.normal(0.0, 0.01, size=211)
    baseline_times = np.asarray([1.0, 5.0, 10.0, 20.0, 40.0])
    baseline_hazard = np.asarray([0.01, 0.04, 0.08, 0.16, 0.30])
    shape = 1.4
    log_scale = 3.0

    params = {
        "cox_coefficients": cox_coefficients,
        "cox_baseline_times": baseline_times,
        "cox_baseline_cumulative_hazard": baseline_hazard,
        "aft_coefficients": aft_coefficients,
        "aft_log_scale_intercept": np.asarray([log_scale]),
        "aft_shape": np.asarray([shape]),
    }
    actual = _predict_base_hazards(x, params)

    cox = CoxPHModel(
        coefficients=cox_coefficients,
        baseline_times=baseline_times,
        baseline_cumulative_hazard=baseline_hazard,
        l2=0.1,
        converged=True,
        iterations=1,
    )
    aft = WeibullAFTModel(
        coefficients=aft_coefficients,
        log_scale_intercept=log_scale,
        shape=shape,
        l2=0.01,
        converged=True,
        iterations=1,
    )

    np.testing.assert_allclose(
        actual["cox_ph"], -np.log(cox.predict_survival(x, horizons)), rtol=1e-12, atol=1e-12
    )
    np.testing.assert_allclose(
        actual["weibull_aft"], -np.log(aft.predict_survival(x, horizons)), rtol=1e-12, atol=1e-12
    )


def _smoothed_class_probabilities(labels, correct_class_mass):
    probabilities = np.full(
        (len(labels), 5),
        (1.0 - correct_class_mass) / 4.0,
        dtype=np.float64,
    )
    probabilities[np.arange(len(labels)), labels] = correct_class_mass
    return probabilities


def test_paired_bootstrap_detects_lower_loss_for_better_cox_predictions():
    labels = np.tile(np.arange(5), 20)
    cox = _smoothed_class_probabilities(labels, 0.8)
    aft = _smoothed_class_probabilities(labels, 0.4)

    result = _paired_stratified_model_bootstrap(
        labels, cox, aft, bootstrap_replicates=100, seed=31
    )

    nll = result["metrics"]["interval_negative_log_likelihood"]
    assert result["status"] == "PAIRED_STRATIFIED_BOOTSTRAP_COMPLETED"
    assert nll["point_estimate_cox_minus_weibull"] < 0
    assert nll["percentile_95_ci"][1] < 0
    assert nll["bootstrap_fraction_delta_below_zero"] == 1.0
    assert nll["replicates"] == 100
    assert set(result["metrics"]["horizons"]) == {"6", "12", "24", "48"}


def test_paired_bootstrap_returns_zero_deltas_for_identical_models():
    labels = np.tile(np.arange(5), 20)
    probabilities = _smoothed_class_probabilities(labels, 0.65)

    result = _paired_stratified_model_bootstrap(
        labels, probabilities, probabilities, bootstrap_replicates=100, seed=32
    )

    for metric in (
        result["metrics"]["interval_negative_log_likelihood"],
        result["metrics"]["multiclass_brier_score"],
    ):
        assert metric["point_estimate_cox_minus_weibull"] == pytest.approx(0.0)
        assert metric["percentile_95_ci"] == pytest.approx([0.0, 0.0])


def test_paired_bootstrap_rejects_probability_rows_that_do_not_sum_to_one():
    labels = np.tile(np.arange(5), 20)
    probabilities = _smoothed_class_probabilities(labels, 0.65)
    invalid = probabilities.copy()
    invalid[0] *= 0.5

    with pytest.raises(ValueError, match="rows summing to one"):
        _paired_stratified_model_bootstrap(
            labels, invalid, probabilities, bootstrap_replicates=100, seed=33
        )


def test_paired_bootstrap_requires_at_least_100_replicates():
    labels = np.tile(np.arange(5), 20)
    probabilities = _smoothed_class_probabilities(labels, 0.65)

    with pytest.raises(ValueError, match="at least 100"):
        _paired_stratified_model_bootstrap(
            labels, probabilities, probabilities, bootstrap_replicates=99, seed=34
        )
