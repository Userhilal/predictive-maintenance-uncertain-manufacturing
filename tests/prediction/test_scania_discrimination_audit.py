"""Data-free unit tests for SCANIA validation-only rank diagnostics."""
import numpy as np
import pytest
from sklearn.metrics import average_precision_score, roc_auc_score

from scripts.scania_discrimination_audit import (
    _classification_metrics,
    _event_by_horizon,
    _paired_diagnostic,
    _risk_by_horizon,
    _weighted_auc_ap_bootstrap,
)
from src.prediction.scania.power_calibration_validation import (
    _stratified_bootstrap_weights,
)


def _observed_interval_probabilities(labels):
    p = np.zeros((len(labels), 5), dtype=np.float64)
    p[np.arange(len(labels)), labels] = 1.0
    return p


def test_horizon_events_obey_published_interval_order():
    labels = np.arange(5)
    assert [_event_by_horizon(labels, h).tolist() for h in (6, 12, 24, 48)] == [
        [0, 0, 0, 0, 1],
        [0, 0, 0, 1, 1],
        [0, 0, 1, 1, 1],
        [0, 1, 1, 1, 1],
    ]


def test_probability_to_horizon_risk_matches_class_semantics():
    labels = np.arange(5)
    probabilities = _observed_interval_probabilities(labels)
    for horizon in (6, 12, 24, 48):
        np.testing.assert_array_equal(
            _risk_by_horizon(probabilities, horizon),
            _event_by_horizon(labels, horizon),
        )


def test_risks_are_cumulative_and_no_arbitrary_horizons():
    probs = np.asarray(
        [[0.90, 0.02, 0.03, 0.04, 0.01],
         [0.50, 0.10, 0.10, 0.20, 0.10]],
        dtype=np.float64,
    )
    risks = [_risk_by_horizon(probs, horizon) for horizon in (6, 12, 24, 48)]
    assert np.all(np.diff(np.stack(risks), axis=0) >= -1e-12)
    with pytest.raises(ValueError, match="Only anonymized horizons"):
        _risk_by_horizon(probs, 36)
    bad = probs.copy()
    bad[0, 0] += 0.1
    with pytest.raises(ValueError, match="class distributions"):
        _risk_by_horizon(bad, 6)


def test_constant_scores_have_no_discriminative_skill():
    y = np.asarray([0] * 80 + [1] * 20)
    metrics = _classification_metrics(y, np.full(len(y), 0.2))
    assert metrics["roc_auc"] == pytest.approx(0.5)
    assert metrics["average_precision"] == pytest.approx(0.2)
    assert metrics["event_count"] == 20
    assert metrics["top_k_ranking"]["1%"]["ties_at_cutoff_possible"] is True


def test_higher_risk_on_events_improves_auc_and_average_precision():
    y = np.asarray([0, 1, 0, 1, 0, 1, 0, 1])
    scores = np.asarray([0.05, 0.95, 0.10, 0.85, 0.15, 0.75, 0.20, 0.65])
    report = _classification_metrics(y, scores)
    assert report["roc_auc"] == pytest.approx(1.0)
    assert report["average_precision"] == pytest.approx(1.0)
    assert report["top_k_ranking"]["10%"]["precision_at_k"] == 1.0


@pytest.mark.parametrize("horizon", [6, 12, 24, 48])
@pytest.mark.parametrize("ties", [False, True])
def test_vectorized_paired_bootstrap_matches_sklearn_with_and_without_ties(
    horizon, ties
):
    labels = np.tile(np.arange(5), 14)
    y = _event_by_horizon(labels, horizon)
    scores = np.linspace(0.02, 0.98, len(labels))
    if ties:
        scores = np.round(scores, 1)
    weights = _stratified_bootstrap_weights(labels, 100, seed=77)
    boot = _weighted_auc_ap_bootstrap(y, scores, weights)
    for replicate in (0, 1, 2, 3, 7, 13, 27, 49, 99):
        sampled_rows = np.repeat(np.arange(len(y)), weights[replicate])
        actual_y = y[sampled_rows]
        actual_scores = scores[sampled_rows]
        assert boot["roc_auc"][replicate] == pytest.approx(
            roc_auc_score(actual_y, actual_scores), abs=1e-12
        )
        assert boot["average_precision"][replicate] == pytest.approx(
            average_precision_score(actual_y, actual_scores), abs=1e-12
        )


def test_same_candidate_and_null_give_zero_paired_delta():
    labels = np.tile(np.arange(5), 10)
    y = _event_by_horizon(labels, 24)
    scores = np.linspace(0.1, 0.9, len(labels))
    weights = _stratified_bootstrap_weights(labels, 100, seed=15)
    boot = _weighted_auc_ap_bootstrap(y, scores, weights)
    point = _classification_metrics(y, scores)
    result = _paired_diagnostic(boot, boot, point, point)
    for statistic in result.values():
        assert statistic["point_delta_candidate_minus_prevalence_baseline"] == pytest.approx(0)
        assert statistic["percentile_95_ci"] == pytest.approx([0, 0])


def test_bootstrap_rejects_missing_binary_outcome_support():
    labels = np.tile(np.arange(5), 5)
    y = np.zeros(len(labels), dtype=np.int64)
    weights = _stratified_bootstrap_weights(labels, 100, seed=26)
    with pytest.raises(ValueError, match="lost an event class"):
        _weighted_auc_ap_bootstrap(y, np.full(len(y), 0.25), weights)


def test_rank_diagnostics_reject_invalid_binary_inputs():
    y = np.asarray([0, 1, 0, 1])
    with pytest.raises(ValueError, match="valid event probabilities"):
        _classification_metrics(y, np.asarray([0.1, -0.2, 0.3, 0.5]))
    with pytest.raises(ValueError, match="both event classes"):
        _classification_metrics(np.zeros(4), np.full(4, 0.2))
