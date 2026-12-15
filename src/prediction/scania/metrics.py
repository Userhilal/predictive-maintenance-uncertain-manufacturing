"""Descriptive internal scores, never threshold selection."""
import math
import numpy as np
from sklearn import metrics as sk


def metrics(y, p, w=None):
    if (y.shape != p.shape or y.ndim != 1 or set(np.unique(y)) != {0, 1}
            or not np.isfinite(p).all() or np.any((p < 0) | (p > 1))
            or w is not None and (w.shape != y.shape or not np.isfinite(w).all()
                                  or np.any(w <= 0))):
        raise ValueError("Invalid binary evaluation")
    cm = sk.confusion_matrix(y, p >= 0.5, labels=[0, 1], sample_weight=w)
    tn, fp, fn, tp = map(float, cm.ravel())
    den = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    return dict(
        AP=float(sk.average_precision_score(y, p, sample_weight=w)),
        AUC=float(sk.roc_auc_score(y, p, sample_weight=w)),
        Brier=float(np.average((y - p)**2, weights=w)),
        LogLoss=float(sk.log_loss(y, p, sample_weight=w)),
        Precision=tp / (tp + fp) if tp + fp else None,
        Recall=tp / (tp + fn),
        F1=2 * tp / (2 * tp + fp + fn),
        F2=5 * tp / (5 * tp + fp + 4 * fn),
        MCC=(tp * tn - fp * fn) / den if den else None,
        BalancedAccuracy=(tp / (tp + fn) + tn / (tn + fp)) / 2,
        confusion=cm.tolist())
