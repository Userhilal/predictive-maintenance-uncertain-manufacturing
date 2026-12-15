"""Numerical invariants only. No generated training or evaluation observations."""
import numpy as np
import pytest
from src.prediction.ai4i.uncertainty import batch, diagnostics, ranks, probability, BUDGETS


def test_endpoints_and_population_sd():
    d = diagnostics([0, .5, 1], np.repeat([[0]*3, [1]*3], 100, axis=0))
    np.testing.assert_allclose(d["entropy"], [0, 1, 0])
    np.testing.assert_allclose(d["dispersion"], .5)
    np.testing.assert_allclose(d["distance"], [.16, .34, .84])


@pytest.mark.parametrize("x", [[], [np.nan], [np.inf], [-.1], [1.1], [[.5]]])
def test_invalid_domain(x):
    with pytest.raises(ValueError):
        probability(x)


@pytest.mark.parametrize("matrix", [np.zeros((199, 2)), np.zeros((200, 1)),
                                    np.full((200, 2), np.nan)])
def test_bad_trees(matrix):
    with pytest.raises(ValueError):
        diagnostics([0, 1], matrix)


def test_tie_order_is_independent_of_input_order():
    ids = np.arange(20)
    r = ranks(ids, np.ones(20), ascending=True)
    assert sorted(r) == list(range(1, 21))
    np.testing.assert_array_equal(r, ranks(ids[::-1], np.ones(20), ascending=True)[::-1])
    for bad_ids, bad_scores in [([1, 1], [1, 2]), ([1], [1, 2]), ([1], [np.inf])]:
        with pytest.raises(ValueError):
            ranks(bad_ids, bad_scores, ascending=False)


def test_empty_denominators_and_budget_rounding():
    p = np.zeros(101)
    _, _, rows = batch(np.arange(101), p, p, diagnostics(p, np.zeros((200, 101))))
    assert len(rows) == 28
    assert [r["pending"] for r in rows[:7]] == list(BUDGETS)
    for r in rows:
        assert r["recall_retained"] is r["fn_capture"] is r["precision_retained"] is None
        assert r["auto_tn"] + r["pending_normals"] == 101
        assert r["coverage"] == (101-r["pending"])/101


def test_pending_is_not_a_detection():
    p = np.array([.16, .15, 0, 1, 0])
    y = [1, 1, 0, 0, 0]
    d = diagnostics(p, np.zeros((200, 5)))
    cells, _, rows = batch(np.arange(5), y, p, d)
    assert list(cells) == ["tp", "fn", "tn", "fp", "tn"]
    row = rows[20]
    assert row["method"] == "distance" and row["pending_tp"] == 1
    assert row["auto_fn"] == 1 and row["detection_all"] == 0
    assert rows[-1]["pending_fn"] == .2
    assert rows[-1]["recall_retained"] == .5
    for r in rows:
        assert r["auto_tp"] + r["auto_fn"] + r["pending_failures"] == pytest.approx(2)
    with pytest.raises(ValueError):
        batch(np.arange(5), y[:-1], p, d)
