"""Frozen G statistics on supplied predictions only. No model or data loading."""
from math import sqrt

import numpy as np
from sklearn.metrics import average_precision_score, log_loss, roc_auc_score

from .academic_freeze import decisions
from .uncertainty import ratio

REPLICATES, MIN_VALID, SEED = 10000, 9500, 42
PRIMARY = ("ap", "roc_auc", "brier", "log_loss", "precision", "recall", "f1",
           "f2", "balanced_accuracy", "mcc")
SECONDARY = ("coverage", "review_fraction", "selective_risk", "retained_recall",
             "automatic_detection", "automatic_miss")
METRICS = PRIMARY + SECONDARY


def check_arrays(y, p):
    y, p = np.asarray(y), np.asarray(p)
    if (p.ndim != 1 or not len(p) or y.shape != p.shape or p.dtype.kind not in "iuf"
            or not np.isin(y, [0, 1]).all() or not np.isfinite(p).all()
            or np.any((p < 0) | (p > 1))):
        raise ValueError("Invalid paired binary labels or probabilities")
    return y.astype(int), p.astype(np.float64)


def from_counts(all_counts, automatic):
    tn, fp, fn, tp = map(int, all_counts)
    a, b, c, d = map(int, automatic)
    n = tn + fp + fn + tp
    pos, neg, kept = tp+fn, tn+fp, a+b+c+d
    if (not n or np.any(np.asarray(automatic) < 0)
            or np.any(np.asarray(automatic) > np.asarray(all_counts))):
        raise ValueError("Inconsistent automatic counts")
    margins = (tp+fp)*pos*neg*(tn+fn)
    return dict(
        precision=ratio(tp, tp+fp), recall=ratio(tp, pos),
        f1=ratio(2*tp, 2*tp+fn+fp), f2=ratio(5*tp, 5*tp+4*fn+fp),
        balanced_accuracy=(tp/pos+tn/neg)/2 if pos and neg else None,
        mcc=ratio(tp*tn-fp*fn, sqrt(margins)),
        coverage=kept/n, review_fraction=(n-kept)/n,
        selective_risk=ratio(b+c, kept), retained_recall=ratio(d, c+d),
        automatic_detection=ratio(d, pos), automatic_miss=ratio(c, pos))


def point(y, p):
    y, p = check_arrays(y, p)
    binary, action = decisions(p)
    auto = action != "REVIEW"
    cells = y*2+binary
    total = np.bincount(cells, minlength=4)
    kept = np.bincount(cells[auto], minlength=4)
    rates = from_counts(total, kept)
    both = np.unique(y).size == 2
    rates.update(ap=float(average_precision_score(y, p)) if both else None,
                 roc_auc=float(roc_auc_score(y, p)) if both else None,
                 brier=float(np.mean((p-y)**2)), log_loss=float(log_loss(y, p, labels=[0, 1])))
    counts = dict(n=len(y), failures=int(y.sum()), automatic=int(auto.sum()),
                  pending=int((~auto).sum()), pending_failures=int(y[~auto].sum()),
                  pending_normals=int((1-y[~auto]).sum()),
                  binary_matrix=total.reshape(2, 2).tolist(),
                  automatic_matrix=kept.reshape(2, 2).tolist())
    if (kept.sum()+counts["pending"] != len(y)
            or kept[2:].sum()+counts["pending_failures"] != y.sum()
            or kept[:2].sum()+counts["pending_normals"] != (1-y).sum()):
        raise ValueError("Unresolved case accounting")
    return counts, rates


def interval(estimate, draws):
    values = np.asarray(draws, dtype=float)
    valid = values[np.isfinite(values)]
    result = dict(valid=len(valid), invalid=len(values)-len(valid), lower=None, upper=None,
                  reason=None, degenerate=None)
    if estimate is None or not np.isfinite(estimate):
        result["reason"] = "undefined_point"
    elif len(valid) < MIN_VALID:
        result["reason"] = "fewer_than_9500_valid"
    else:
        lo, hi = np.quantile(valid, [.025, .975], method="linear")
        result.update(lower=float(lo), upper=float(hi), degenerate=bool(lo == hi))
    return result


def paired_draws(y):
    rng = np.random.default_rng(SEED)
    negative, positive = (np.flatnonzero(y == label) for label in (0, 1))
    for _ in range(REPLICATES):
        yield np.concatenate([rng.choice(g, size=g.size, replace=True) for g in (negative, positive)])


def _sample_metrics(labels, scores, cells, pending, indices):
    """Exact tied-score AP and ROC via grouped counts. Indices shared by both policies."""
    y, p = labels[indices], scores[indices]
    sampled = cells[indices]
    rates = from_counts(np.bincount(sampled, minlength=4),
                        np.bincount(sampled[~pending[indices]], minlength=4))
    # Descending unique scores. All tied examples enter the same PR and ROC step.
    _, group = np.unique(-p, return_inverse=True)
    sizes = np.bincount(group)
    positives = np.bincount(group, weights=y)
    negatives = sizes-positives
    tp = positives.cumsum()
    fp = negatives.cumsum()
    rates["ap"] = float(np.dot(positives, tp/(tp+fp))/tp[-1])
    rates["roc_auc"] = float(np.dot(negatives, tp-.5*positives)/(tp[-1]*fp[-1]))
    rates["brier"] = float(np.mean((p-y)**2))
    eps = np.finfo(np.float64).eps
    rates["log_loss"] = float(-np.log(np.clip(np.where(y == 1, p, 1-p), eps, 1-eps)).mean())
    return rates


def bootstrap(y, p):
    y, p = check_arrays(y, p)
    _, estimates = point(y, p)
    if np.unique(y).size != 2:
        return dict(status="unsupported_single_class", attempted=0, intervals={})
    binary, action = decisions(p)
    cells, pending = 2*y+binary, action == "REVIEW"
    samples = {k: np.empty(REPLICATES) for k in METRICS}
    for i, idx in enumerate(paired_draws(y)):
        rates = _sample_metrics(y, p, cells, pending, idx)
        for key in METRICS:
            samples[key][i] = np.nan if rates[key] is None else rates[key]
    return dict(status="conditional_fixed_predictions", attempted=REPLICATES,
                intervals={key: interval(estimates[key], samples[key]) for key in METRICS})
