"""Public, data-free tests of the SCANIA pre-test release gate."""

import numpy as np
import pytest
from sklearn.model_selection import StratifiedKFold

from scripts.scania_release_readiness import (
    _is_complete_power_fold_run,
    _quality_vs_no_feature,
    prevalence_only_oof,
)


def test_prevalence_reference_uses_only_each_fold_training_labels():
    labels = np.repeat(np.arange(5), [70, 10, 10, 10, 10])
    probabilities = prevalence_only_oof(labels, folds=5, seed=13)
    splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=13)
    for training_rows, held_out in splitter.split(np.zeros(len(labels)), labels):
        expected = np.bincount(labels[training_rows], minlength=5) / len(training_rows)
        np.testing.assert_allclose(
            probabilities[held_out],
            np.tile(expected, (len(held_out), 1)),
        )
    assert np.all(probabilities > 0)
    np.testing.assert_allclose(probabilities.sum(axis=1), 1.0)


def test_prevalence_reference_is_deterministic():
    labels = np.repeat(np.arange(5), [70, 10, 10, 10, 10])
    np.testing.assert_array_equal(
        prevalence_only_oof(labels, 5, 20261216),
        prevalence_only_oof(labels, 5, 20261216),
    )


def test_prevalence_reference_rejects_unsupported_class_and_folds():
    labels = np.repeat(np.arange(5), [70, 10, 10, 10, 10])
    with pytest.raises(ValueError, match="support every fold"):
        prevalence_only_oof(labels, folds=11)
    with pytest.raises(ValueError, match="support every fold"):
        prevalence_only_oof(labels[labels != 1], folds=5)


def test_fold_stability_rejects_optimizer_failure_and_boundary_hits():
    def fold(i, *, fail=False, boundary=False):
        return {
            "fold": i,
            "intercept_only": {
                "optimizer_success": True,
                "boundary_hit": False,
            },
            "power_sensitivity": {
                "optimizer_success": not fail,
                "boundary_hit": boundary,
            },
        }

    good = [fold(i) for i in range(1, 6)]
    assert _is_complete_power_fold_run(good, [], 5)
    assert not _is_complete_power_fold_run(good, [{"fold": 1}], 5)
    assert not _is_complete_power_fold_run(good[:4], [], 5)
    assert not _is_complete_power_fold_run(
        [fold(1, boundary=True), *good[1:]], [], 5
    )
    assert not _is_complete_power_fold_run(
        [fold(1, fail=True), *good[1:]], [], 5
    )


def _comparison(nll_point, nll_ci, brier_point, brier_ci):
    return {
        "status": "PAIRED_STRATIFIED_BOOTSTRAP_COMPLETED",
        "metrics": {
            "interval_negative_log_likelihood": {
                "point_estimate_left_minus_right": nll_point,
                "percentile_95_ci": nll_ci,
            },
            "multiclass_brier_score": {
                "point_estimate_left_minus_right": brier_point,
                "percentile_95_ci": brier_ci,
            },
        },
    }


def test_null_reference_gate_requires_both_loss_intervals_below_zero():
    strong = _comparison(-0.02, [-0.03, -0.01], -0.003, [-0.004, -0.001])
    assert _quality_vs_no_feature(strong)["passed_internal_gate"]
    weak_brier = _comparison(-0.02, [-0.03, -0.01], -0.001, [-0.004, 0.001])
    assert not _quality_vs_no_feature(weak_brier)["passed_internal_gate"]
    weak_nll = _comparison(0.01, [-0.01, 0.03], -0.002, [-0.003, -0.001])
    assert not _quality_vs_no_feature(weak_nll)["passed_internal_gate"]


def test_null_reference_gate_blocks_incomplete_comparisons():
    result = _quality_vs_no_feature({"status": "PAIRED_COMPARISON_BLOCKED"})
    assert not result["passed_internal_gate"]
