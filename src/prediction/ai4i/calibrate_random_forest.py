"""Step 5.1.3 Task A: Train-only OOF calibration; Validation-only comparison."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import StratifiedKFold
from sklearn.utils.class_weight import compute_class_weight

from .baseline_config import build_baseline_estimators
from .data_loader import load_development_data, verify_development_sources
from .feature_contract import (
    FEATURE_COLUMNS, NUMERIC_FEATURES, PROJECT_ROOT, STAGE6_DIR, load_source_contract, sha256_file,
)
from .train_validate_baselines import _binary_metrics, validate_preconditions

ARCHIVE = PROJECT_ROOT / "reports/ai4i/step512_local/archive_baseline"
ARCHIVE_HASHES = {
    "validation_report.json": "4d3123c7efc1adc86d45e301834602a16daa767494cc2589bdcc00e39f4dd5cc",
    "validation_predictions.csv": "89e1889eb890e0a49febba88354048c1ff573a28c1aab210b54d49e28ecec3a2",
}
OUTPUT_ROOT = PROJECT_ROOT / "reports/ai4i/step513_local"
METHODS = ("raw", "sigmoid", "isotonic")
PRECISION = dict(zip(NUMERIC_FEATURES, (1, 1, 0, 1, 0)))
THRESHOLDS = tuple(i / 100 for i in range(101))
SEED = 42
N_FOLDS = 5


class CalibrationError(RuntimeError):
    pass


def verify_archive() -> dict:
    actual = {name: sha256_file(ARCHIVE / name) for name in ARCHIVE_HASHES}
    if actual != ARCHIVE_HASHES:
        raise CalibrationError("Archived baseline fingerprint mismatch.")
    return actual


def reconstruct_train(X: pd.DataFrame, contract: dict) -> tuple[pd.DataFrame, dict]:
    """Invert verified affine transformation; restore published numeric precision."""
    if tuple(X.columns) != FEATURE_COLUMNS:
        raise CalibrationError("Unexpected feature order.")
    out = X.copy(deep=True)
    audit = {}
    fitted = contract["numeric_fitted_original_train_only"]
    by_name = {p["derived_feature_name"]: p for p in fitted.values()}
    if set(by_name) != set(NUMERIC_FEATURES):
        raise CalibrationError("Unexpected contract normalization parameters.")
    for col in NUMERIC_FEATURES:
        p = by_name[col]
        mu = float(p["train_only_mean"])
        sigma = float(p["train_only_population_std"])
        if not np.isfinite([mu, sigma]).all() or sigma <= 0:
            raise CalibrationError("Invalid original normalization.")
        physical = X[col].to_numpy(dtype=float) * sigma + mu
        rounded = np.round(physical, PRECISION[col])
        residual = float(np.max(np.abs(physical - rounded)))
        if not np.isfinite(physical).all() or residual > 1e-8:
            raise CalibrationError(f"{col}: inverse precision check failed.")
        if not np.isclose(rounded.min(), p["train_only_min_observed"], rtol=0, atol=1e-8):
            raise CalibrationError(f"{col}: minimum mismatch.")
        if not np.isclose(rounded.max(), p["train_only_max_observed"], rtol=0, atol=1e-8):
            raise CalibrationError(f"{col}: maximum mismatch.")
        if not np.allclose((rounded - mu) / sigma, X[col], rtol=0, atol=1e-10):
            raise CalibrationError(f"{col}: roundtrip mismatch.")
        out[col] = rounded
        audit[col] = {"max_rounding_residual": residual}
    return out, audit


def fold_transform(fit: pd.DataFrame, held: pd.DataFrame):
    """Fit numerical normalization only on the fold's fitting rows."""
    a, b = fit.copy(deep=True), held.copy(deep=True)
    cols = list(NUMERIC_FEATURES)
    mu = a[cols].mean()
    sigma = a[cols].std(ddof=0)
    if not np.isfinite(sigma.to_numpy()).all() or (sigma <= 0).any():
        raise CalibrationError("Invalid fold standard deviation.")
    a[cols] = (a[cols] - mu) / sigma
    b[cols] = (b[cols] - mu) / sigma
    return a, b, {"mean": mu.to_dict(), "population_std": sigma.to_dict()}


def positive_scores(estimator, X):
    p = estimator.predict_proba(X)
    if list(estimator.classes_) != [0, 1] or p.shape != (len(X), 2):
        raise CalibrationError("Invalid binary score interface.")
    scores = p[:, 1]
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise CalibrationError("Invalid probability scores.")
    return scores


def train_oof(template, physical, y, udi):
    scores = np.full(len(y), np.nan)
    assigned = np.zeros(len(y), dtype=int)
    folds = []
    splitter = StratifiedKFold(n_splits=N_FOLDS, shuffle=True, random_state=SEED)
    for number, (fit_idx, held_idx) in enumerate(splitter.split(physical, y), 1):
        if np.intersect1d(fit_idx, held_idx).size:
            raise CalibrationError("Fold row overlap.")
        if set(udi.iloc[fit_idx]) & set(udi.iloc[held_idx]):
            raise CalibrationError("Fold UDI overlap.")
        a, b, stats = fold_transform(physical.iloc[fit_idx], physical.iloc[held_idx])
        fit_y = y[fit_idx]
        weights = compute_class_weight("balanced", classes=np.array([0, 1]), y=fit_y)
        rf = clone(template).set_params(class_weight={i: float(w) for i, w in enumerate(weights)})
        rf.fit(a, fit_y)
        scores[held_idx] = positive_scores(rf, b)
        assigned[held_idx] += 1
        folds.append({
            "fold": number, "fit_rows": len(fit_idx), "held_rows": len(held_idx),
            "fit_failures": int(fit_y.sum()), "held_failures": int(y[held_idx].sum()),
            "class_weight": {i: float(w) for i, w in enumerate(weights)},
            "fold_only_normalization": stats,
        })
    if not np.all(assigned == 1) or not np.isfinite(scores).all():
        raise CalibrationError("OOF coverage invalid.")
    return scores, folds


def reliability_bins(y, scores):
    """Five quantile intervals; equal scores remain together; report support."""
    bounds = np.unique(np.quantile(scores, np.linspace(0, 1, 6)))
    groups = np.searchsorted(bounds[1:-1], scores, side="right")
    return [
        {"count": int(mask.sum()), "failures": int(y[mask].sum()),
         "mean_probability": float(scores[mask].mean()),
         "observed_fraction": float(y[mask].mean()),
         "min_probability": float(scores[mask].min()),
         "max_probability": float(scores[mask].max())}
        for i in np.unique(groups) for mask in [groups == i]
    ]


def evaluate(y, scores):
    reference = _binary_metrics(y, scores, 0.5)
    # Fixed grid including endpoints and low calibrated scores.
    candidates = []
    for threshold in THRESHOLDS:
        m = _binary_metrics(y, scores, threshold)
        candidates.append({k: m[k] for k in ("threshold", "precision", "recall", "f2", "false_positives", "false_negatives")})
    best = max(candidates, key=lambda m: (m["f2"], m["precision"], m["threshold"]))
    return {
        "brier_score": reference["brier_score"],
        "log_loss": float(log_loss(y, scores, labels=[0, 1])),
        "average_precision": reference["average_precision"],
        "roc_auc": reference["roc_auc"],
        "reference_0_5": reference,
        "exploratory_threshold": _binary_metrics(y, scores, best["threshold"]),
        "threshold_candidates": candidates,
        "reliability_bins": reliability_bins(y, scores),
    }


def run(authorized=False):
    if authorized is not True:
        raise CalibrationError("Explicit --authorize-calibration required.")
    before = verify_archive()
    validate_preconditions()
    sources = verify_development_sources()
    data = load_development_data()
    feature_hashes = {
        p.source_file: p.source_sha256 for p in (data.train, data.validation)
    }
    if any(sha256_file(STAGE6_DIR / name) != digest for name, digest in feature_hashes.items()):
        raise CalibrationError("Development feature fingerprint mismatch.")
    contract = load_source_contract()
    physical, audit = reconstruct_train(data.train.X, contract)
    y = data.train.y.to_numpy(dtype=int)
    vy = data.validation.y.to_numpy(dtype=int)
    template = build_baseline_estimators()["random_forest"]
    oof, folds = train_oof(template, physical, y, data.train.udi)
    # Fixed, unweighted sigmoid regression on OOF scores; not classical
    # Platt target smoothing. Isotonic is monotone with clipped extrapolation.
    sigmoid = LogisticRegression(C=100.0, solver="lbfgs", max_iter=1000, random_state=SEED)
    sigmoid.fit(oof.reshape(-1, 1), y)
    if np.max(sigmoid.n_iter_) >= sigmoid.max_iter:
        raise CalibrationError("Sigmoid optimization did not converge.")
    if sigmoid.coef_[0, 0] <= 0:
        raise CalibrationError("Sigmoid is not increasing.")
    isotonic = IsotonicRegression(increasing=True, out_of_bounds="clip")
    isotonic.fit(oof, y)
    # Refit exact original approved forest on original full Train features.
    full = clone(template).fit(data.train.X, data.train.y)
    raw = positive_scores(full, data.validation.X)
    old = pd.read_csv(ARCHIVE / "validation_predictions.csv")
    old = old[old.model_name == "random_forest"].set_index("source_udi")
    if not old.index.is_unique or set(old.index) != set(data.validation.udi):
        raise CalibrationError("Archived validation identities differ.")
    old = old.loc[data.validation.udi.to_numpy()]
    if not np.array_equal(old.actual_failure.to_numpy(), vy):
        raise CalibrationError("Archived validation labels differ.")
    delta = float(np.max(np.abs(raw - old.probability_failure.to_numpy())))
    if delta > 1e-10:
        raise CalibrationError(f"Raw baseline reproduction failed: {delta}")
    scores = {"raw": raw, "sigmoid": positive_scores(sigmoid, raw.reshape(-1, 1)),
              "isotonic": isotonic.predict(raw)}
    metrics = {name: evaluate(vy, scores[name]) for name in METHODS}
    ranked = sorted(METHODS, key=lambda n: (metrics[n]["brier_score"], metrics[n]["log_loss"], METHODS.index(n)))
    if verify_archive() != before or verify_development_sources() != sources:
        raise CalibrationError("Source/archive fingerprint changed.")
    if any(sha256_file(STAGE6_DIR / name) != digest for name, digest in feature_hashes.items()):
        raise CalibrationError("Development feature files changed.")
    report = {
        "status": "STEP513_TASK_A_VALIDATION_COMPARISON",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "train_rows": len(y), "train_failures": int(y.sum()),
        "validation_rows": len(vy), "validation_failures": int(vy.sum()),
        "folds": folds, "inverse_audit": audit,
        "source_provenance": data.summary(),
        "archive_sha256": before, "raw_baseline_max_score_difference": delta,
        "oof_rows": len(oof), "oof_coverage": "exactly_once",
        "calibrator_fit_partition": "train_oof_only",
        "sigmoid_parameters": {"C": 100.0, "coef": float(sigmoid.coef_[0, 0]), "intercept": float(sigmoid.intercept_[0])},
        "isotonic_knot_count": len(isotonic.X_thresholds_),
        "isotonic_knots": {"x": isotonic.X_thresholds_.tolist(), "y": isotonic.y_thresholds_.tolist()},
        "threshold_grid": list(THRESHOLDS),
        "seed": SEED,
        "development_feature_sha256": feature_hashes,
        "metrics": metrics, "ranked_by_brier_then_log_loss": ranked,
        "selection_status": "exploratory_not_frozen",
        "test_loaded": False, "test_release_authorized": False,
        "limitations": [
            "Validation previously used to choose RF; not an independent test.",
            "OOF models have smaller training sets than the refitted full RF.",
            "50 validation failures; calibration estimates uncertain.",
            "F2 thresholds exploratory; no industrial cost optimum.",
            "No production model serialized; no final calibration selection.",
        ],
    }
    directory = OUTPUT_ROOT / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "calibration_report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    pd.DataFrame({"source_udi": data.validation.udi.to_numpy(), "actual_failure": vy, **scores}).to_csv(directory / "validation_calibration_scores.csv", index=False)
    pd.DataFrame({"source_udi": data.train.udi.to_numpy(), "actual_failure": y, "oof_score": oof}).to_csv(directory / "train_oof_scores.csv", index=False)
    return {"status": report["status"], "output_dir": str(directory),
            "raw_baseline_max_score_difference": delta,
            "ranked_by_brier_then_log_loss": ranked,
            "metrics": {n: {k: metrics[n][k] for k in ("brier_score", "log_loss", "average_precision", "roc_auc", "exploratory_threshold", "reliability_bins")} for n in METHODS},
            "test_loaded": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorize-calibration", action="store_true")
    args = parser.parse_args()
    if not args.authorize_calibration:
        parser.error("Explicit --authorize-calibration required.")
    print(json.dumps(run(True), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
