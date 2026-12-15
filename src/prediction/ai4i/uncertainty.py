"""Task B. Pure diagnostics and fixed-capacity batch review."""
from hashlib import sha256

import numpy as np
from scipy.special import xlogy

THRESHOLD = 0.16
BUDGETS = (0, 1, 2, 5, 10, 15, 20)
CELLS = ("tn", "fp", "fn", "tp")


def probability(values, ndim=1):
    x = np.asarray(values, dtype=float)
    if x.ndim != ndim or not x.size or not np.isfinite(x).all() or (x < 0).any() or (x > 1).any():
        raise ValueError("Invalid probability shape or domain")
    return x


def diagnostics(calibrated, trees):
    p = probability(calibrated)
    matrix = probability(trees, 2)
    if matrix.shape != (200, len(p)):
        raise ValueError("Expected 200 aligned trees")
    return {
        "entropy": -(xlogy(p, p) + xlogy(1-p, 1-p)) / np.log(2),
        "dispersion": matrix.std(axis=0, ddof=0),
        "distance": np.abs(p - THRESHOLD),
    }


def ranks(udi, values, *, ascending):
    ids = np.asarray(udi)
    x = np.asarray(values, dtype=float)
    if (ids.ndim != 1 or ids.dtype.kind not in "iu" or len(np.unique(ids)) != ids.size
            or x.shape != ids.shape or not x.size or not np.isfinite(x).all()):
        raise ValueError("Invalid identities or indicator")
    ties = [sha256(f"task-b:42:{i}".encode()).hexdigest() for i in ids]
    order = np.lexsort((ids, ties, x if ascending else -x))
    return np.argsort(order) + 1


def ratio(a, b):
    return a / b if b else None


def review_row(method, budget, total, pending, boundary_ties=None):
    auto = {key: total[key] - pending[key] for key in CELLS}
    n = sum(total.values())
    k = n * budget // 100
    failures = total["tp"] + total["fn"]
    return dict(
        method=method, budget_pct=budget, pending=k, coverage=(n-k)/n,
        **{"auto_" + key: auto[key] for key in CELLS},
        **{"pending_" + key: pending[key] for key in CELLS},
        pending_failures=pending["fn"] + pending["tp"],
        pending_normals=pending["fp"] + pending["tn"],
        risk=ratio(auto["fp"] + auto["fn"], n-k),
        recall_retained=ratio(auto["tp"], auto["tp"] + auto["fn"]),
        precision_retained=ratio(auto["tp"], auto["tp"] + auto["fp"]),
        detection_all=ratio(auto["tp"], failures),
        missed_all=ratio(auto["fn"], failures),
        fn_capture=ratio(pending["fn"], total["fn"]),
        boundary_ties=boundary_ties,
    )


def batch(udi, y, calibrated, indicators):
    p = probability(calibrated)
    y = np.asarray(y)
    if y.shape != p.shape or np.shape(udi) != p.shape or not np.isin(y, [0, 1]).all():
        raise ValueError("Invalid labels or dimensions")
    cell = np.array(CELLS)[2*y.astype(int) + (p >= THRESHOLD)]
    total = {key: int(sum(cell == key)) for key in CELLS}
    rows, positions = [], {}
    n = len(p)
    for method in ("entropy", "dispersion", "distance"):
        values = np.asarray(indicators[method])
        rank = ranks(udi, values, ascending=method == "distance")
        positions[method] = rank
        for b in BUDGETS:
            k = n*b // 100
            held = cell[rank <= k]
            pending = {key: int(sum(held == key)) for key in CELLS}
            ties = int(np.sum(values == values[rank == k][0])) if k else 0
            rows.append(review_row(method, b, total, pending, ties))
    for b in BUDGETS:
        k = n*b // 100
        expected = {key: count*k/n for key, count in total.items()}
        rows.append(review_row("random", b, total, expected))
    return cell, positions, rows
