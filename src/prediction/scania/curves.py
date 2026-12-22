"""Survival curves of the saved Cox and Weibull parameters at any list of steps."""
import numpy as np


def survival_curves(matrix, params, steps):
    """Return one survival probability per row and step, for each model."""
    steps = np.asarray(steps, dtype=float)
    at = np.searchsorted(params["cox_baseline_times"], steps, side="right") - 1
    base = np.where(at < 0, 0, params["cox_baseline_cumulative_hazard"][np.maximum(at, 0)])
    risk = np.exp(np.clip(matrix @ params["cox_coefficients"], -50, 50))
    shape = float(params["aft_shape"][0])
    scale = np.exp(np.clip(params["aft_log_scale_intercept"][0] + matrix @ params["aft_coefficients"], -50, 50))
    return {"cox_ph": np.exp(-risk[:, None] * base),
            "weibull_aft": np.exp(-(steps / scale[:, None]) ** shape)}
