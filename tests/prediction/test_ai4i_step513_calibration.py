"""Data-independent checks; numerical fixtures are not project observations."""
import numpy as np
import pandas as pd
import pytest
from src.prediction.ai4i import calibrate_random_forest as c


def test_authorization_before_any_io(monkeypatch):
    monkeypatch.setattr(c, "verify_archive", lambda: pytest.fail("unauthorized IO"))
    with pytest.raises(c.CalibrationError, match="authorize"):
        c.run()


def test_archive_mismatch_fails_closed(monkeypatch, tmp_path):
    monkeypatch.setattr(c, "ARCHIVE", tmp_path)
    for name in c.ARCHIVE_HASHES:
        (tmp_path / name).write_text("integrity test")
    with pytest.raises(c.CalibrationError, match="fingerprint"):
        c.verify_archive()


def test_fold_statistics_do_not_use_held_rows():
    # Mathematical test fixture only; never used as training data.
    fit = pd.DataFrame({col: [1., 3.] for col in c.FEATURE_COLUMNS})
    held = pd.DataFrame({col: [100.] for col in c.FEATURE_COLUMNS})
    fit_before = fit.copy()
    held_before = held.copy()
    a, b, stats = c.fold_transform(fit, held)
    for col in c.NUMERIC_FEATURES:
        assert stats["mean"][col] == 2
        assert stats["population_std"][col] == 1
        assert a[col].tolist() == [-1., 1.]
        assert b[col].tolist() == [98.]
    pd.testing.assert_frame_equal(fit, fit_before)
    pd.testing.assert_frame_equal(held, held_before)


def test_fold_zero_variance_rejected():
    x = pd.DataFrame({col: [1., 1.] for col in c.FEATURE_COLUMNS})
    with pytest.raises(c.CalibrationError, match="standard deviation"):
        c.fold_transform(x, x)


def test_bins_preserve_support_and_ties():
    y = np.array([0, 0, 1, 1])
    p = np.array([.1, .1, .8, .8])
    bins = c.reliability_bins(y, p)
    assert sum(b["count"] for b in bins) == 4
    assert sum(b["failures"] for b in bins) == 2
    assert len(bins) == 2


def test_constant_scores_one_bin():
    bins = c.reliability_bins(np.array([0, 1]), np.array([.2, .2]))
    assert len(bins) == 1
    assert bins[0]["count"] == 2
    assert bins[0]["observed_fraction"] == .5


def test_threshold_grid_includes_low_scores_and_endpoints():
    assert len(c.THRESHOLDS) == 101
    assert c.THRESHOLDS[0] == 0
    assert c.THRESHOLDS[-1] == 1
    assert .01 in c.THRESHOLDS


def test_inverse_round_trip_and_precision_guard():
    x = pd.DataFrame({col: [-1., 1.] for col in c.FEATURE_COLUMNS})
    contract = {"numeric_fitted_original_train_only": {
        col: {"derived_feature_name": col, "train_only_mean": 10.,
              "train_only_population_std": 2., "train_only_min_observed": 8.,
              "train_only_max_observed": 12.} for col in c.NUMERIC_FEATURES}}
    raw, audit = c.reconstruct_train(x, contract)
    assert all(raw[col].tolist() == [8., 12.] for col in c.NUMERIC_FEATURES)
    assert all(v["max_rounding_residual"] == 0 for v in audit.values())
    x.loc[0, c.NUMERIC_FEATURES[0]] = -.99
    with pytest.raises(c.CalibrationError, match="precision"):
        c.reconstruct_train(x, contract)
