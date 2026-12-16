"""Data-free reference checks for paired risk ranking and top-k capacity."""
import math

import numpy as np
import pytest

from scripts.scania_discrimination_audit import (
    _classification_metrics,
    _event_by_horizon,
    _weighted_auc_ap_bootstrap,
)
from scripts.scania_paired_ranking_capacity import (
    CANDIDATES,
    _paired_capacity_comparison,
    _paired_summary,
    _weighted_topk_event_counts,
)
from src.prediction.scania.power_calibration_validation import (
    _stratified_bootstrap_weights,
)


@pytest.mark.parametrize("horizon", [6, 12, 24, 48])
@pytest.mark.parametrize("tie_scores", [False, True])
def test_weighted_topk_matches_explicit_resampling(horizon, tie_scores):
    labels = np.tile(np.arange(5), 20)
    y = _event_by_horizon(labels, horizon)
    scores = np.linspace(0.02, 0.98, len(labels))
    if tie_scores:
        scores = np.round(scores, 1)
    weights = _stratified_bootstrap_weights(labels, 100, seed=235)
    weighted = _weighted_topk_event_counts(y, scores, weights)

    for replicate in (0, 1, 2, 10, 23, 50, 75, 99):
        sampled_rows = np.repeat(np.arange(len(labels)), weights[replicate])
        sorted_rows = np.argsort(-scores[sampled_rows], kind="mergesort")
        for fraction in (0.01, 0.05, 0.10):
            k = max(1, math.ceil(len(labels) * fraction))
            observed = int(y[sampled_rows][sorted_rows[:k]].sum())
            assert weighted[f"{fraction:.0%}"][replicate] == observed


def _candidate(labels, scores, weights):
    y = _event_by_horizon(labels, 24)
    return {
        "point": _classification_metrics(y, scores),
        "bootstrap": _weighted_auc_ap_bootstrap(y, scores, weights),
        "bootstrap_topk": _weighted_topk_event_counts(y, scores, weights),
    }


def test_paired_same_candidate_has_zero_metric_and_topk_differences():
    labels = np.tile(np.arange(5), 20)
    weights = _stratified_bootstrap_weights(labels, 100, seed=29)
    scores = np.linspace(0.02, 0.98, len(labels))
    candidate = _candidate(labels, scores, weights)

    result = _paired_capacity_comparison(
        candidate, candidate, event_count=int((labels >= 2).sum())
    )
    for name in ("roc_auc", "average_precision"):
        assert result[name]["left_minus_right_point_delta"] == pytest.approx(0)
        assert result[name]["paired_percentile_95_ci"] == pytest.approx([0, 0])
    for record in result["capacity"].values():
        assert record["paired_extra_events_captured"]["left_minus_right_point_delta"] == 0
        assert record["paired_extra_events_captured"]["paired_percentile_95_ci"] == [0, 0]
        assert record["paired_event_recall_delta"]["paired_percentile_95_ci"] == [0, 0]


def test_pairwise_contrasts_reverse_sign_when_candidates_are_swapped():
    labels = np.tile(np.arange(5), 20)
    weights = _stratified_bootstrap_weights(labels, 100, seed=17)
    y = _event_by_horizon(labels, 24)
    strong = _candidate(labels, np.where(y, 0.82, 0.18), weights)
    weak = _candidate(labels, np.where(y, 0.18, 0.82), weights)

    forward = _paired_capacity_comparison(strong, weak, int(y.sum()))
    reversed_result = _paired_capacity_comparison(weak, strong, int(y.sum()))
    for name in ("roc_auc", "average_precision"):
        assert forward[name]["left_minus_right_point_delta"] > 0
        assert reversed_result[name]["left_minus_right_point_delta"] == pytest.approx(
            -forward[name]["left_minus_right_point_delta"]
        )
        assert forward[name]["paired_percentile_95_ci"][0] > 0
        assert reversed_result[name]["paired_percentile_95_ci"][1] < 0
    top = forward["capacity"]["10%"]
    assert top["left_observed_events_captured"] >= top["right_observed_events_captured"]
    assert top["paired_extra_events_captured"]["left_minus_right_point_delta"] > 0


def test_fixed_capacity_reports_non_events_and_uses_same_slots():
    labels = np.tile(np.arange(5), 20)
    weights = _stratified_bootstrap_weights(labels, 100, seed=49)
    scores = np.linspace(0.01, 0.99, len(labels))
    candidate = _candidate(labels, scores, weights)
    result = _paired_capacity_comparison(
        candidate, candidate, event_count=int((labels >= 2).sum())
    )
    for record in result["capacity"].values():
        k = record["review_slots"]
        assert record["left_observed_events_captured"] + (
            record["left_observed_non_events_in_review_slots"]
        ) == k
        assert record["left_observed_events_captured"] == (
            record["right_observed_events_captured"]
        )


def test_bootstrap_validator_rejects_invalid_and_unaligned_inputs():
    labels = np.tile(np.arange(5), 10)
    y = _event_by_horizon(labels, 6)
    scores = np.linspace(0.02, 0.98, len(labels))
    weights = _stratified_bootstrap_weights(labels, 100, seed=7)
    invalid = weights.copy()
    invalid[0, 0] += 1

    with pytest.raises(ValueError, match="Invalid binary outcomes"):
        _weighted_topk_event_counts(y, scores, invalid)
    with pytest.raises(ValueError, match="Invalid binary outcomes"):
        _weighted_topk_event_counts(y, np.full(len(y), -0.1), weights)
    with pytest.raises(ValueError, match="Invalid binary outcomes"):
        _weighted_topk_event_counts(np.zeros(len(y), dtype=np.int64), scores, weights)


def test_paired_summary_is_conditional_not_significance_test():
    left_boot = np.linspace(0.6, 0.7, 100)
    right_boot = np.linspace(0.5, 0.6, 100)
    result = _paired_summary(0.70, 0.60, left_boot, right_boot)
    assert result["left_minus_right_point_delta"] == pytest.approx(0.10)
    assert result["paired_percentile_95_ci"] == pytest.approx([0.10, 0.10])
    assert result["status"] == "EXPLORATORY_NOT_MULTIPLICITY_ADJUSTED"
    with pytest.raises(ValueError, match="aligned"):
        _paired_summary(0.7, 0.5, left_boot, right_boot[:99])


def test_all_four_candidate_names_are_distinct():
    assert len(CANDIDATES) == 4
    assert len(set(CANDIDATES)) == 4
