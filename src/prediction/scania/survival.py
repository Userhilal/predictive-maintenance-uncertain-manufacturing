"""Censoring-aware survival primitives for SCANIA time-to-recorded-repair.

This module deliberately does not call the target a physical RUL. It models
time from a documented as-of sensor landmark to the first recorded repair or
right-censoring endpoint.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize


def _validate_survival_arrays(durations, events, x=None):
    durations = np.asarray(durations, dtype=np.float64)
    events = np.asarray(events, dtype=np.uint8)
    if durations.ndim != 1 or events.shape != durations.shape or len(durations) < 2:
        raise ValueError("durations/events must be aligned non-empty vectors")
    if not np.isfinite(durations).all() or np.any(durations <= 0):
        raise ValueError("durations must be finite and strictly positive")
    if not np.isin(events, (0, 1)).all() or not np.any(events == 1):
        raise ValueError("events must be binary and include at least one event")
    if x is not None:
        x = np.asarray(x, dtype=np.float64)
        if x.ndim != 2 or x.shape[0] != len(durations) or not np.isfinite(x).all():
            raise ValueError("features must be a finite 2-D matrix aligned to durations")
    return durations, events, x


@dataclass(frozen=True)
class KaplanMeierCurve:
    times: np.ndarray
    survival: np.ndarray
    at_risk: np.ndarray
    events: np.ndarray
    censored: np.ndarray
    confidence_lower: np.ndarray
    confidence_upper: np.ndarray
    greenwood_variance: np.ndarray


def kaplan_meier(durations, events) -> KaplanMeierCurve:
    """Estimate a right-continuous Kaplan-Meier curve; events win same-time ties."""
    durations, events, _ = _validate_survival_arrays(durations, events)
    order = np.argsort(durations, kind="mergesort")
    sorted_times = durations[order]
    unique_times = np.unique(sorted_times)
    survival = []
    at_risk_values = []
    event_values = []
    censored_values = []
    lower_values = []
    upper_values = []
    variance_values = []
    greenwood_sum = 0.0
    current = 1.0
    n = len(durations)
    for t in unique_times:
        mask = durations == t
        d = int(np.sum(events[mask] == 1))
        c = int(np.sum(events[mask] == 0))
        risk = n - int(np.searchsorted(sorted_times, t, side="left"))
        if d:
            current *= 1.0 - d / risk
            if risk > d:
                greenwood_sum += d / (risk * (risk - d))
            else:
                greenwood_sum = float("inf")
        variance = current * current * greenwood_sum if np.isfinite(greenwood_sum) else 0.0
        if 0.0 < current < 1.0 and np.isfinite(greenwood_sum):
            theta = np.log(-np.log(current))
            se_theta = np.sqrt(greenwood_sum) / abs(np.log(current))
            lower = float(np.exp(-np.exp(theta + 1.96 * se_theta)))
            upper = float(np.exp(-np.exp(theta - 1.96 * se_theta)))
        else:
            lower = current
            upper = current
        at_risk_values.append(risk)
        event_values.append(d)
        censored_values.append(c)
        survival.append(current)
        lower_values.append(lower)
        upper_values.append(upper)
        variance_values.append(variance)
    return KaplanMeierCurve(
        times=unique_times.astype(np.float64),
        survival=np.asarray(survival, dtype=np.float64),
        at_risk=np.asarray(at_risk_values, dtype=np.int64),
        events=np.asarray(event_values, dtype=np.int64),
        censored=np.asarray(censored_values, dtype=np.int64),
        confidence_lower=np.asarray(lower_values, dtype=np.float64),
        confidence_upper=np.asarray(upper_values, dtype=np.float64),
        greenwood_variance=np.asarray(variance_values, dtype=np.float64),
    )


def survival_at(curve: KaplanMeierCurve, time: float, *, left_limit: bool = False) -> float:
    """Evaluate a KM step function. left_limit=True returns G(t-) for IPCW."""
    side = "left" if left_limit else "right"
    index = int(np.searchsorted(curve.times, float(time), side=side)) - 1
    return 1.0 if index < 0 else float(curve.survival[index])


def concordance_index(durations, events, risk_scores) -> float:
    """Harrell's C; larger risk means earlier event. Censored-before-event pairs are ignored."""
    durations, events, _ = _validate_survival_arrays(durations, events)
    risk = np.asarray(risk_scores, dtype=np.float64)
    if risk.shape != durations.shape or not np.isfinite(risk).all():
        raise ValueError("risk_scores must be finite and aligned")
    comparable = 0
    concordant = 0.0
    event_indices = np.flatnonzero(events == 1)
    for i in event_indices:
        later = durations > durations[i]
        count = int(later.sum())
        if not count:
            continue
        comparable += count
        concordant += float(np.sum(risk[i] > risk[later]))
        concordant += 0.5 * float(np.sum(risk[i] == risk[later]))
    if comparable == 0:
        raise ValueError("No comparable event pairs")
    return concordant / comparable


def ipcw_brier_score(
    durations,
    events,
    predicted_survival,
    train_durations,
    train_events,
    horizon: float,
    *,
    minimum_censor_survival: float = 0.05,
):
    """Uno-style IPCW Brier score at one horizon; censored-before-horizon rows are unknown."""
    durations, events, _ = _validate_survival_arrays(durations, events)
    train_durations, train_events, _ = _validate_survival_arrays(train_durations, train_events)
    pred = np.asarray(predicted_survival, dtype=np.float64)
    if pred.shape != durations.shape or not np.isfinite(pred).all() or np.any((pred < 0) | (pred > 1)):
        raise ValueError("predicted_survival must be probabilities aligned to durations")
    if not np.isfinite(horizon) or horizon <= 0:
        raise ValueError("horizon must be positive and finite")

    censoring_curve = kaplan_meier(train_durations, 1 - train_events)
    g_horizon = survival_at(censoring_curve, horizon)
    if g_horizon < minimum_censor_survival:
        return None

    known_event = (events == 1) & (durations <= horizon)
    known_survivor = durations > horizon
    weights = np.zeros(len(durations), dtype=np.float64)
    outcomes = np.zeros(len(durations), dtype=np.float64)

    weights[known_survivor] = 1.0 / g_horizon
    outcomes[known_survivor] = 1.0
    for i in np.flatnonzero(known_event):
        g_before = survival_at(censoring_curve, float(durations[i]), left_limit=True)
        if g_before < minimum_censor_survival:
            continue
        weights[i] = 1.0 / g_before

    usable = weights > 0
    if not usable.any():
        return None
    return float(np.average((outcomes[usable] - pred[usable]) ** 2, weights=weights[usable]))


def integrated_brier_score(
    durations,
    events,
    predicted_survival,
    train_durations,
    train_events,
    horizons,
):
    """Trapezoidal mean of IPCW Brier scores over supported horizons."""
    horizons = np.asarray(horizons, dtype=np.float64)
    pred = np.asarray(predicted_survival, dtype=np.float64)
    if pred.shape != (len(durations), len(horizons)):
        raise ValueError("predicted_survival must have shape (n_samples, n_horizons)")
    values = []
    supported_times = []
    for j, horizon in enumerate(horizons):
        score = ipcw_brier_score(
            durations, events, pred[:, j], train_durations, train_events, float(horizon)
        )
        if score is not None:
            supported_times.append(float(horizon))
            values.append(score)
    if len(values) < 2:
        return {"ibs": None, "supported_horizons": supported_times, "brier_scores": values}
    span = supported_times[-1] - supported_times[0]
    if span <= 0:
        return {"ibs": None, "supported_horizons": supported_times, "brier_scores": values}
    return {
        "ibs": float(np.trapezoid(values, supported_times) / span),
        "supported_horizons": supported_times,
        "brier_scores": values,
    }


@dataclass
class CoxPHModel:
    coefficients: np.ndarray
    baseline_times: np.ndarray
    baseline_cumulative_hazard: np.ndarray
    l2: float
    converged: bool
    iterations: int

    def risk_score(self, x):
        x = np.asarray(x, dtype=np.float64)
        if x.ndim != 2 or x.shape[1] != len(self.coefficients) or not np.isfinite(x).all():
            raise ValueError("Invalid Cox features")
        return x @ self.coefficients

    def predict_survival(self, x, horizons):
        x = np.asarray(x, dtype=np.float64)
        horizons = np.asarray(horizons, dtype=np.float64)
        if x.ndim != 2 or x.shape[1] != len(self.coefficients) or not np.isfinite(x).all():
            raise ValueError("Invalid Cox features")
        if horizons.ndim != 1 or not np.isfinite(horizons).all() or np.any(horizons <= 0):
            raise ValueError("Invalid horizons")
        eta = np.clip(self.risk_score(x), -50.0, 50.0)
        indices = np.searchsorted(self.baseline_times, horizons, side="right") - 1
        base = np.zeros(len(horizons), dtype=np.float64)
        valid = indices >= 0
        base[valid] = self.baseline_cumulative_hazard[indices[valid]]
        return np.exp(-np.exp(eta[:, None]) * base[None, :])


def fit_cox_ph(x, durations, events, *, l2: float = 0.1, max_iter: int = 300) -> CoxPHModel:
    """Fit a Breslow-ties Cox PH model with L2 regularization and a train-only baseline."""
    durations, events, x = _validate_survival_arrays(durations, events, x)
    if not np.isfinite(l2) or l2 < 0:
        raise ValueError("l2 must be non-negative")
    n_events = int(events.sum())
    p = x.shape[1]
    order = np.argsort(-durations, kind="mergesort")
    sorted_times = durations[order]
    sorted_x = x[order]
    event_times = np.unique(durations[events == 1])

    def objective(beta):
        eta = x @ beta
        shift = float(np.max(eta))
        weights = np.exp(np.clip(eta - shift, -745.0, 0.0))
        ordered_weights = weights[order]
        cumulative_zero = np.cumsum(ordered_weights)
        cumulative_one = np.cumsum(ordered_weights[:, None] * sorted_x, axis=0)
        log_likelihood = 0.0
        gradient = np.zeros(p, dtype=np.float64)
        for t in event_times:
            end = int(np.searchsorted(-sorted_times, -t, side="right")) - 1
            event_mask = (durations == t) & (events == 1)
            d = int(event_mask.sum())
            denominator = cumulative_zero[end]
            log_likelihood += float(eta[event_mask].sum() - d * (np.log(denominator) + shift))
            gradient += x[event_mask].sum(axis=0) - d * cumulative_one[end] / denominator
        loss = -log_likelihood / n_events + 0.5 * l2 * float(beta @ beta)
        grad = -gradient / n_events + l2 * beta
        return loss, grad

    result = minimize(
        objective,
        np.zeros(p, dtype=np.float64),
        method="L-BFGS-B",
        jac=True,
        options={"maxiter": int(max_iter), "ftol": 1e-10, "maxls": 30},
    )
    if not np.isfinite(result.x).all() or not np.isfinite(result.fun):
        raise RuntimeError("Cox optimization returned non-finite parameters")

    eta = np.clip(x @ result.x, -50.0, 50.0)
    order = np.argsort(-durations, kind="mergesort")
    sorted_times = durations[order]
    log_cumulative = np.logaddexp.accumulate(eta[order])
    increments = []
    for t in event_times:
        end = int(np.searchsorted(-sorted_times, -t, side="right")) - 1
        d = int(np.sum((durations == t) & (events == 1)))
        log_increment = np.log(float(d)) - float(log_cumulative[end])
        increments.append(float(np.exp(np.clip(log_increment, -745.0, 700.0))))
    increments = np.asarray(increments, dtype=np.float64)
    cumulative_hazard = np.cumsum(increments)
    return CoxPHModel(
        coefficients=np.asarray(result.x, dtype=np.float64),
        baseline_times=event_times.astype(np.float64),
        baseline_cumulative_hazard=cumulative_hazard,
        l2=float(l2),
        converged=bool(result.success),
        iterations=int(result.nit),
    )


@dataclass
class WeibullAFTModel:
    coefficients: np.ndarray
    log_scale_intercept: float
    shape: float
    l2: float
    converged: bool
    iterations: int

    def scale(self, x):
        x = np.asarray(x, dtype=np.float64)
        if x.ndim != 2 or x.shape[1] != len(self.coefficients) or not np.isfinite(x).all():
            raise ValueError("Invalid AFT features")
        return np.exp(np.clip(self.log_scale_intercept + x @ self.coefficients, -50.0, 50.0))

    def predict_survival(self, x, horizons):
        horizons = np.asarray(horizons, dtype=np.float64)
        if horizons.ndim != 1 or not np.isfinite(horizons).all() or np.any(horizons <= 0):
            raise ValueError("Invalid horizons")
        scale = self.scale(x)
        log_ratio = np.log(horizons[None, :]) - np.log(scale[:, None])
        cumulative_hazard = np.exp(np.clip(self.shape * log_ratio, -50.0, 50.0))
        return np.exp(-cumulative_hazard)

    def predict_quantile(self, x, q: float):
        if not 0 < q < 1:
            raise ValueError("q must be strictly between 0 and 1")
        scale = self.scale(x)
        return scale * np.power(-np.log1p(-q), 1.0 / self.shape)


def fit_weibull_aft(
    x,
    durations,
    events,
    *,
    l2: float = 0.01,
    max_iter: int = 500,
) -> WeibullAFTModel:
    """Fit a regularized Weibull AFT model with right-censored likelihood."""
    durations, events, x = _validate_survival_arrays(durations, events, x)
    if not np.isfinite(l2) or l2 < 0:
        raise ValueError("l2 must be non-negative")
    log_t = np.log(durations)
    n = len(durations)
    p = x.shape[1]
    initial = np.zeros(p + 2, dtype=np.float64)
    initial[p] = float(np.median(log_t))
    initial[p + 1] = 0.0

    def objective(theta):
        beta = theta[:p]
        log_scale = theta[p] + x @ beta
        log_shape = float(theta[p + 1])
        shape = float(np.exp(log_shape))
        z = log_t - log_scale
        power = np.exp(np.clip(shape * z, -50.0, 50.0))
        d = events.astype(np.float64)
        log_likelihood = d * (log_shape - log_scale + (shape - 1.0) * z) - power
        d_loglik_d_logscale = shape * (power - d)
        d_loglik_d_logshape = d + shape * z * (d - power)
        loss = -float(np.mean(log_likelihood)) + 0.5 * l2 * float(beta @ beta)
        grad = np.empty_like(theta)
        grad[:p] = -(x.T @ d_loglik_d_logscale) / n + l2 * beta
        grad[p] = -float(np.mean(d_loglik_d_logscale))
        grad[p + 1] = -float(np.mean(d_loglik_d_logshape))
        return loss, grad

    bounds = [(None, None)] * p + [(-10.0, 10.0), (-3.0, 3.0)]
    result = minimize(
        objective,
        initial,
        method="L-BFGS-B",
        jac=True,
        bounds=bounds,
        options={"maxiter": int(max_iter), "ftol": 1e-10, "maxls": 30},
    )
    if not np.isfinite(result.x).all() or not np.isfinite(result.fun):
        raise RuntimeError("Weibull AFT optimization returned non-finite parameters")
    return WeibullAFTModel(
        coefficients=np.asarray(result.x[:p], dtype=np.float64),
        log_scale_intercept=float(result.x[p]),
        shape=float(np.exp(result.x[p + 1])),
        l2=float(l2),
        converged=bool(result.success),
        iterations=int(result.nit),
    )
