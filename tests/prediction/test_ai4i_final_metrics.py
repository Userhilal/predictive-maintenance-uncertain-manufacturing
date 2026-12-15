"""G1 mathematical controls. No AI4I result is inferred from fixtures."""
import numpy as np
import pytest

from src.prediction.ai4i import final_metrics as m


def test_two_policies():
    counts, rates = m.point([0, 0, 1, 1, 0, 1], [0, 1, 1, 0, .16, .1])
    assert counts["binary_matrix"] == [[1, 2], [2, 1]]
    assert counts["automatic_matrix"] == [[1, 1], [1, 1]]
    assert counts["pending_failures"] == counts["pending_normals"] == 1
    assert rates["precision"] == rates["recall"] == rates["f2"] == 1/3
    assert rates["automatic_detection"] == rates["automatic_miss"] == 1/3
    assert rates["retained_recall"] == rates["selective_risk"] == .5
    assert rates["mcc"] == pytest.approx(-1/3)


def test_all_pending():
    counts, rates = m.point([0, 1], [.16, .16])
    assert counts["pending"] == 2 and counts["automatic"] == 0
    assert rates["selective_risk"] is rates["retained_recall"] is rates["mcc"] is None
    assert rates["ap"] == rates["roc_auc"] == .5
    assert rates["automatic_detection"] == 0


def test_no_automatic_positive_or_miss():
    counts, rates = m.point([0, 1], [0, .1])
    assert counts["automatic_matrix"] == [[1, 0], [0, 0]]
    assert rates["precision"] is rates["retained_recall"] is None
    assert rates["selective_risk"] == rates["automatic_miss"] == 0


def test_single_class():
    _, rates = m.point([0, 0], [0, .01])
    for k in ("ap", "roc_auc", "balanced_accuracy", "mcc", "f1", "recall", "automatic_miss"):
        assert rates[k] is None
    assert m.bootstrap([1, 1], [.1, .2])["attempted"] == 0


def test_validity_threshold_and_linear_percentiles():
    values = np.r_[np.arange(9500), np.full(500, np.nan)]
    r = m.interval(1, values)
    assert r["valid"] == 9500 and r["invalid"] == 500
    assert r["lower"] == pytest.approx(.025*9499)
    assert r["upper"] == pytest.approx(.975*9499)
    values[0] = np.inf
    assert m.interval(1, values)["reason"] == "fewer_than_9500_valid"
    assert m.interval(None, np.zeros(10000))["reason"] == "undefined_point"


def test_constant_full_reproducible_bootstrap():
    y, p = [1, 0, 0, 1], [0., 0., 0., 0.]
    a = m.bootstrap(y, p)
    assert a == m.bootstrap(y, p)
    assert a["attempted"] == 10000
    r = a["intervals"]
    assert r["ap"]["lower"] == r["ap"]["upper"] == .5
    assert r["coverage"]["degenerate"]
    assert r["precision"]["invalid"] == r["mcc"]["invalid"] == 10000
    assert r["retained_recall"]["upper"] == 0


def test_draws_and_metrics_match_frozen_definitions():
    y = np.array([0, 1, 0, 1, 1, 0, 1, 0])
    p = np.array([0., .1, .1, .16, .65, 1., 0., .65])
    binary, policy = m.decisions(p)
    generator = m.paired_draws(y)
    reference = np.random.default_rng(42)
    for _ in range(25):
        i = next(generator)
        np.testing.assert_array_equal(i, np.r_[reference.choice([0, 2, 5, 7], 4),
                                               reference.choice([1, 3, 4, 6], 4)])
        fast = m._sample_metrics(y, p, 2*y+binary, policy == "REVIEW", i)
        _, direct = m.point(y[i], p[i])
        for k in m.METRICS:
            if direct[k] is None:
                assert fast[k] is None
            else:
                assert fast[k] == pytest.approx(direct[k], abs=1e-12, rel=0)


@pytest.mark.parametrize("y,p", [([], []), ([2], [.1]), ([0], [np.nan]), ([1], [np.inf]),
                                  ([1], [-.01]), ([0], [1.1]), ([0], [.1, .2])])
def test_bad_inputs(y, p):
    with pytest.raises(ValueError):
        m.point(y, p)
