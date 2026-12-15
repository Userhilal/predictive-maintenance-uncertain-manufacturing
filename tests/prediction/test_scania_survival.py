import numpy as np
import pytest

from src.prediction.scania.survival import (
    concordance_index,
    fit_cox_ph,
    fit_weibull_aft,
    ipcw_brier_score,
    kaplan_meier,
    survival_at,
)


def test_kaplan_meier_handles_same_time_event_and_censor():
    curve = kaplan_meier(
        np.array([1.0, 2.0, 2.0, 3.0]),
        np.array([1, 1, 0, 0], dtype=np.uint8),
    )
    assert curve.times.tolist() == [1.0, 2.0, 3.0]
    assert curve.at_risk.tolist() == [4, 3, 1]
    assert curve.events.tolist() == [1, 1, 0]
    assert curve.censored.tolist() == [0, 1, 1]
    assert np.allclose(curve.survival, [0.75, 0.5, 0.5])
    assert np.all(curve.confidence_lower <= curve.survival)
    assert np.all(curve.confidence_upper >= curve.survival)
    assert np.all((curve.confidence_lower >= 0) & (curve.confidence_upper <= 1))
    assert survival_at(curve, 2.0, left_limit=True) == pytest.approx(0.75)
    assert survival_at(curve, 2.0) == pytest.approx(0.5)


def test_concordance_orientation_and_ties():
    durations = np.array([1.0, 2.0, 3.0, 4.0])
    events = np.array([1, 1, 1, 0], dtype=np.uint8)
    risk = np.array([4.0, 3.0, 2.0, 1.0])
    assert concordance_index(durations, events, risk) == pytest.approx(1.0)
    assert concordance_index(durations, events, -risk) == pytest.approx(0.0)
    assert concordance_index(durations, events, np.zeros(4)) == pytest.approx(0.5)


def _right_censored_fixture():
    rng = np.random.default_rng(17)
    n = 450
    x = rng.normal(size=(n, 3))
    scale = np.exp(2.0 - 0.7 * x[:, 0] + 0.3 * x[:, 1])
    shape = 1.5
    event_time = scale * (-np.log(rng.random(n))) ** (1.0 / shape)
    censor_time = rng.exponential(12.0, size=n) + 1.0
    durations = np.minimum(event_time, censor_time)
    events = (event_time <= censor_time).astype(np.uint8)
    return x, durations, events


def test_weibull_aft_recovers_direction_and_valid_survival():
    x, durations, events = _right_censored_fixture()
    model = fit_weibull_aft(x, durations, events, l2=0.001)
    assert model.converged
    assert model.coefficients[0] < 0
    assert model.coefficients[1] > 0
    horizons = np.array([2.0, 5.0, 10.0])
    survival = model.predict_survival(x[:20], horizons)
    assert survival.shape == (20, 3)
    assert np.isfinite(survival).all()
    assert np.all((survival >= 0) & (survival <= 1))
    assert np.all(np.diff(survival, axis=1) <= 1e-12)
    q10 = model.predict_quantile(x[:20], 0.10)
    q90 = model.predict_quantile(x[:20], 0.90)
    assert np.all(q10 < q90)


def test_cox_ph_recovers_risk_direction_and_valid_survival():
    x, durations, events = _right_censored_fixture()
    model = fit_cox_ph(x, durations, events, l2=0.1)
    assert model.converged
    assert model.coefficients[0] > 0
    assert model.coefficients[1] < 0
    survival = model.predict_survival(x[:12], np.array([2.0, 5.0, 10.0]))
    assert survival.shape == (12, 3)
    assert np.isfinite(survival).all()
    assert np.all((survival >= 0) & (survival <= 1))
    assert np.all(np.diff(survival, axis=1) <= 1e-12)


def test_ipcw_brier_ignores_censored_before_horizon():
    train_t = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    train_e = np.array([1, 1, 0, 1, 0, 1], dtype=np.uint8)
    test_t = np.array([1.0, 2.5, 5.0, 7.0])
    test_e = np.array([1, 0, 1, 0], dtype=np.uint8)
    predicted = np.array([0.1, 0.4, 0.3, 0.8])
    score = ipcw_brier_score(test_t, test_e, predicted, train_t, train_e, 3.0)
    assert score is not None
    assert 0 <= score <= 1


def test_invalid_censoring_inputs_fail_closed():
    with pytest.raises(ValueError):
        kaplan_meier(np.array([0.0, 1.0]), np.array([1, 0]))
    with pytest.raises(ValueError):
        kaplan_meier(np.array([1.0, 2.0]), np.array([0, 0]))
