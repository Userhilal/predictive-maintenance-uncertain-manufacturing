import numpy as np
import pytest

from src.prediction.scania.interval_calibration import _metrics
from src.prediction.scania.prevalence_sensitivity import (
    _metric_summary,
    _paired_prevalence_comparison,
    _prevalence_diagnostics,
    _unstratified_bootstrap_weights,
)


def _probabilities(labels, correct_mass):
    probabilities = np.full(
        (len(labels), 5), (1.0 - correct_mass) / 4.0, dtype=np.float64
    )
    probabilities[np.arange(len(labels)), labels] = correct_mass
    return probabilities


def test_unstratified_bootstrap_reproducible_but_class_counts_not_fixed():
    labels = np.tile(np.arange(5), 12)
    w1 = _unstratified_bootstrap_weights(labels, 100, seed=123)
    w2 = _unstratified_bootstrap_weights(labels, 100, seed=123)

    np.testing.assert_array_equal(w1, w2)
    assert w1.shape == (100, 60)
    assert np.all(w1.sum(axis=1) == 60)
    assert np.all(w1 >= 0)
    # Unlike the class-stratified bootstrap, class totals must fluctuate.
    assert np.unique(w1[:, labels == 2].sum(axis=1)).size > 1


def test_class_prevalence_and_event_counts_use_only_observed_labels():
    labels = np.tile(np.arange(5), 10)
    weights = _unstratified_bootstrap_weights(labels, 100, seed=321)
    result = _prevalence_diagnostics(labels, weights)

    assert result["class_counts_not_fixed"] is True
    assert result["class_counts"]["1"]["observed_count"] == 10
    assert result["class_counts"]["1"]["observed_fraction"] == pytest.approx(0.2)
    assert [result["event_by_horizon"][h]["observed_event_count"]
            for h in ("6", "12", "24", "48")] == [10, 20, 30, 40]
    assert all(
        len(result["class_counts"][str(k)]["bootstrap_count_percentile_95"]) == 2
        for k in range(5)
    )


def test_identical_models_have_zero_paired_macro_and_horizon_deltas():
    labels = np.tile(np.arange(5), 15)
    probabilities = _probabilities(labels, 0.7)
    weights = _unstratified_bootstrap_weights(labels, 100, seed=100)
    result = _paired_prevalence_comparison(
        labels, probabilities, probabilities, weights,
        left_name="Same A", right_name="Same B",
    )

    for section in ("primary_losses", "equal_class_weight_losses_exploratory"):
        for metric in result[section].values():
            assert metric["point_estimate_left_minus_right"] == pytest.approx(0)
            assert metric["percentile_95_ci"] == pytest.approx([0, 0])
    for class_item in result["within_class_losses"].values():
        for name in ("interval_negative_log_likelihood", "multiclass_brier_score"):
            assert class_item[name]["point_estimate_left_minus_right"] == pytest.approx(0)
    for items in result["boundary_losses_and_calibration_gaps"].values():
        for metric in items.values():
            assert metric["point_estimate_left_minus_right"] == pytest.approx(0)


def test_better_candidate_has_lower_nll_and_brier_both_micro_and_macro():
    labels = np.tile(np.arange(5), 20)
    good = _probabilities(labels, 0.8)
    weak = _probabilities(labels, 0.4)
    weights = _unstratified_bootstrap_weights(labels, 100, seed=88)
    result = _paired_prevalence_comparison(
        labels, good, weak, weights,
        left_name="Better", right_name="Worse",
    )
    for section in ("primary_losses", "equal_class_weight_losses_exploratory"):
        for item in result[section].values():
            assert item["point_estimate_left_minus_right"] < 0
            assert item["percentile_95_ci"][1] < 0
            assert item["valid_replicates"] == 100


def test_missing_rare_class_draws_are_explicit_and_never_imputed():
    labels = np.tile(np.arange(5), 5)
    probabilities = _probabilities(labels, 0.65)
    w = np.zeros((100, 25), dtype=np.int32)
    w[:50, 0] = 25  # These resamples contain only the observed class 0.
    w[50:, [0, 1, 2, 3, 4]] = 0  # Overridden by explicit valid class support.
    for index, klass in enumerate(range(5)):
        w[50:, np.flatnonzero(labels == klass)[0]] = 5

    result = _paired_prevalence_comparison(
        labels, probabilities, probabilities, w,
        left_name="L", right_name="R",
    )
    rare = result["within_class_losses"]["1"]["interval_negative_log_likelihood"]
    macro = result["equal_class_weight_losses_exploratory"]["interval_negative_log_likelihood"]
    assert rare["valid_replicates"] == 50
    assert rare["missing_replicates"] == 50
    assert macro["valid_replicates"] == 50
    assert macro["missing_replicates"] == 50


def test_unstratified_vectorized_bootstrap_matches_explicit_row_reference():
    labels = np.tile(np.arange(5), 14)
    left = _probabilities(labels, 0.63)
    right = _probabilities(labels, 0.57)
    # Deterministic variation between observed rows.
    left[:, 0] += np.linspace(-0.01, 0.01, len(labels))
    left /= left.sum(axis=1, keepdims=True)
    weights = _unstratified_bootstrap_weights(labels, 100, seed=43)
    result = _paired_prevalence_comparison(
        labels, left, right, weights,
        left_name="Left", right_name="Right",
    )

    manual_nll = []
    manual_brier = []
    manual_gap = []
    manual_macro = []
    for row_weights in weights:
        rows = np.repeat(np.arange(len(labels)), row_weights)
        y = labels[rows]
        l = _metrics(y, left[rows])
        r = _metrics(y, right[rows])
        manual_nll.append(
            l["interval_negative_log_likelihood"]
            - r["interval_negative_log_likelihood"]
        )
        manual_brier.append(
            l["multiclass_brier_score"] - r["multiclass_brier_score"]
        )
        h_l = l["horizon_diagnostics"]["24"]
        h_r = r["horizon_diagnostics"]["24"]
        manual_gap.append(
            abs(h_l["event_rate_gap_predicted_minus_observed"])
            - abs(h_r["event_rate_gap_predicted_minus_observed"])
        )
        if len(np.unique(y)) == 5:
            class_deltas = []
            for klass in range(5):
                mask = y == klass
                l_c = _metrics(y[mask], left[rows][mask])
                r_c = _metrics(y[mask], right[rows][mask])
                class_deltas.append(
                    l_c["interval_negative_log_likelihood"]
                    - r_c["interval_negative_log_likelihood"]
                )
            manual_macro.append(np.mean(class_deltas))

    comparisons = [
        (manual_nll, result["primary_losses"]["interval_negative_log_likelihood"]),
        (manual_brier, result["primary_losses"]["multiclass_brier_score"]),
        (manual_gap, result["boundary_losses_and_calibration_gaps"]["24"]["absolute_event_rate_gap"]),
        (manual_macro, result["equal_class_weight_losses_exploratory"]["interval_negative_log_likelihood"]),
    ]
    for manual, metric in comparisons:
        np.testing.assert_allclose(
            metric["percentile_95_ci"],
            np.quantile(manual, [0.025, 0.975]),
            rtol=0, atol=1e-11,
        )


def test_invalid_probabilities_and_weights_are_rejected():
    labels = np.tile(np.arange(5), 10)
    probs = _probabilities(labels, 0.7)
    weights = _unstratified_bootstrap_weights(labels, 100, seed=56)
    bad_probs = probs.copy()
    bad_probs[0] /= 2
    with pytest.raises(ValueError, match="rows summing to one"):
        _paired_prevalence_comparison(
            labels, bad_probs, probs, weights,
            left_name="L", right_name="R",
        )
    bad_weights = weights.copy()
    bad_weights[0, 0] = -1
    with pytest.raises(ValueError, match="nonnegative"):
        _paired_prevalence_comparison(
            labels, probs, probs, bad_weights,
            left_name="L", right_name="R",
        )
    with pytest.raises(ValueError, match="At least 100"):
        _unstratified_bootstrap_weights(labels, 99, seed=56)


def test_summary_refuses_to_invent_missing_bootstrap_support():
    summary = _metric_summary(-0.2, [np.nan] * 80 + [-0.1] * 20)
    assert summary["valid_replicates"] == 20
    assert summary["missing_replicates"] == 80
    assert summary["percentile_95_ci"] == pytest.approx([-0.1, -0.1])
    blocked = _metric_summary(-0.2, [np.nan] * 95 + [-0.1] * 5)
    assert blocked["status"] == "INSUFFICIENT_BOOTSTRAP_SUPPORT"
    assert blocked["percentile_95_ci"] is None
