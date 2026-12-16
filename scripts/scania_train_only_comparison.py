"""Approval-gated 48-step IPCW comparison. This runner has no Official Test reader."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score

from src.prediction.scania.survival import kaplan_meier, survival_at
from src.rag.cli import _ignored_output

ROOT = Path(__file__).resolve().parents[1]
PROPOSAL = ROOT / "docs/modeling/scania_train_only_comparison_proposal.md"
HORIZON = 48
SEED = 20261217
C = 1.0
REPLICATES = 2000
SPEC = {"horizon": HORIZON, "landmark_seed": SEED, "ridge_c": C, "replicates": REPLICATES,
        "weighting": "marginal_training_only_kaplan_meier", "split": "train_fit_internal_holdout"}


def fingerprint(content):
    return hashlib.sha256(content).hexdigest()


def approved_manifest(path, trusted):
    if path is None or not trusted:
        raise PermissionError("Independent scientific approval and its out-of-band SHA-256 are required before reading training data.")
    if path.suffix.lower() != ".json" or path.is_symlink():
        raise PermissionError("Supply a standalone JSON approval manifest.")
    with path.open("rb") as stream:
        data = stream.read(65_537)
    if len(data) > 65_536:
        raise PermissionError("Approval manifest exceeds the size limit.")
    if fingerprint(data) != trusted.lower():
        raise PermissionError("The approval manifest does not match the trusted fingerprint.")
    approval = json.loads(data)
    required = {"g_floor", "effective_fraction_floor", "weight_cap_sensitivity"}
    if (approval.get("schema") != "scania-train-only-comparison-approval-v1"
            or approval.get("scope") != "ORIGINAL_TRAIN_INTERNAL_HOLDOUT_ONLY"
            or approval.get("decision") != "INDEPENDENT_SCIENTIFIC_APPROVAL"
            or approval.get("official_test_authorized") is not False
            or not isinstance(approval.get("review_reference"), str) or not approval["review_reference"].strip()
            or approval.get("proposal_sha256") != fingerprint(PROPOSAL.read_bytes())
            or approval.get("runner_sha256") != fingerprint(Path(__file__).read_bytes())
            or approval.get("specification") != SPEC
            or not isinstance(approval.get("support"), dict) or set(approval["support"]) != required):
        raise PermissionError("Approval does not cover this exact runner, protocol, support criteria and source scope.")
    values = approval["support"]
    if (any(type(value) not in (int, float) or not np.isfinite(value) for value in values.values())
            or not 0 < values["g_floor"] <= 1 or not 0 < values["effective_fraction_floor"] <= 1
            or not 1 <= values["weight_cap_sensitivity"] <= 1e6):
        raise PermissionError("Independent review must specify valid numerical support and sensitivity criteria.")
    return approval


def weights_and_labels(durations, events, censoring, support):
    repaired = (events == 1) & (durations <= HORIZON)
    observed_free = durations > HORIZON
    known = repaired | observed_free
    probabilities = np.array([survival_at(censoring, t, left_limit=True) for t in durations[repaired]])
    g_horizon = survival_at(censoring, HORIZON)
    observed_g = np.concatenate((probabilities, [g_horizon]))
    if not known.any() or observed_g.min() < support["g_floor"]:
        raise ValueError("Prespecified positivity failed. The comparison must abstain.")
    weights = np.zeros(len(durations), dtype=float)
    weights[repaired] = 1 / probabilities
    weights[observed_free] = 1 / g_horizon
    effective = float(weights.sum() ** 2 / np.dot(weights, weights))
    if effective / len(durations) < support["effective_fraction_floor"]:
        raise ValueError("Prespecified effective sample support failed.")
    labels = np.full(len(durations), -1, dtype=np.int8)
    labels[repaired] = 1
    labels[observed_free] = 0
    return labels, weights, {
        "repair_by_horizon": int(repaired.sum()), "known_event_free": int(observed_free.sum()),
        "unknown": int((~known).sum()), "at_risk_at_horizon": int((durations >= HORIZON).sum()),
        "g_at_horizon": g_horizon, "minimum_g": float(observed_g.min()), "effective_sample_size": effective,
        "positive_weight_quantiles": np.quantile(weights[known], [0, .5, .95, 1]).tolist(),
    }


def prepare(train, train_age, hold, hold_age):
    median = np.nanmedian(train, axis=0)
    if not np.isfinite(median).all():
        raise ValueError("A sensor lacks training support.")
    train_imputed = np.column_stack((np.where(np.isnan(train), median, train), train_age))
    hold_imputed = np.column_stack((np.where(np.isnan(hold), median, hold), hold_age))
    means = train_imputed.mean(axis=0)
    scales = train_imputed.std(axis=0)
    scales[scales == 0] = 1
    return (np.column_stack(((train_imputed - means) / scales, np.isnan(train))),
            np.column_stack(((hold_imputed - means) / scales, np.isnan(hold))))


def losses(y, p):
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return np.column_stack((-(y * np.log(p) + (1 - y) * np.log1p(-p)), (y - p) ** 2))


def calibration(y, p, weights):
    edges = (0, .01, .025, .05, .10, 1.000001)
    return [{"interval": [low, min(1., high)], "rows": int(mask.sum()),
             "predicted": float(np.average(p[mask], weights=weights[mask])),
             "observed_ipcw": float(np.average(y[mask], weights=weights[mask]))}
            for low, high in zip(edges, edges[1:])
            if (mask := (p >= low) & (p < high)).any()]


def compare(cohort, approval):
    fit = cohort.partitions == "train_fit"
    hold = cohort.partitions == "internal_holdout"
    ids = np.asarray(cohort.vehicle_ids)
    if not fit.any() or not hold.any() or not (fit | hold).all() or len(set(ids)) != len(ids):
        raise ValueError("Original disjoint vehicle partitions are required.")
    censoring = kaplan_meier(cohort.durations[fit], 1 - cohort.events[fit])
    support = approval["support"]
    fit_y, fit_w, fit_stats = weights_and_labels(cohort.durations[fit], cohort.events[fit], censoring, support)
    hold_y, hold_w, hold_stats = weights_and_labels(cohort.durations[hold], cohort.events[hold], censoring, support)
    x, validation = prepare(cohort.features[fit], cohort.landmark_times[fit],
                            cohort.features[hold], cohort.landmark_times[hold])
    train_known, hold_known = fit_y >= 0, hold_y >= 0
    if any(np.unique(labels).size != 2 for labels in (fit_y[train_known], hold_y[hold_known])):
        raise ValueError("Both event states are required in fit and internal assessment.")
    model = LogisticRegression(C=C, solver="lbfgs", max_iter=1000)
    model.fit(x[train_known], fit_y[train_known], sample_weight=fit_w[train_known])
    if model.n_iter_[0] >= model.max_iter:
        raise ValueError("The predeclared ridge model did not converge.")
    probability = model.predict_proba(validation)[:, 1]
    y = hold_y[hold_known]
    p = probability[hold_known]
    w = hold_w[hold_known]
    baseline = float(np.average(fit_y[train_known], weights=fit_w[train_known]))
    candidate_losses, reference_losses = losses(y, p), losses(y, np.full(len(y), baseline))
    deltas = np.zeros((len(hold_y), 2))
    deltas[hold_known] = candidate_losses - reference_losses
    rng = np.random.default_rng(SEED)
    paired = []
    for _ in range(REPLICATES):
        sampled = rng.integers(len(hold_y), size=len(hold_y))
        if hold_w[sampled].sum():
            paired.append(np.average(deltas[sampled], axis=0, weights=hold_w[sampled]))
    if len(paired) != REPLICATES:
        raise ValueError("Empty weighted bootstrap replicate. Do not publish a partial comparison.")
    cap = support["weight_cap_sensitivity"]
    return {
        "status": "EXPLORATORY_RESEARCH_ONLY", "specification": SPEC, "source_sha256": cohort.audit["source_sha256"],
        "partition_sha256": {label: fingerprint("\n".join(sorted(ids[mask])).encode()) for label, mask in
                             (("train_fit", fit), ("internal_holdout", hold))},
        "support": {"train_fit": fit_stats, "internal_holdout": hold_stats},
        "proper_loss_order": ["binary_log_loss", "brier"],
        "candidate": np.average(candidate_losses, weights=w, axis=0).tolist(),
        "no_feature": np.average(reference_losses, weights=w, axis=0).tolist(),
        "candidate_minus_reference": np.average(deltas, weights=hold_w, axis=0).tolist(),
        "paired_95_interval": np.quantile(paired, [.025, .975], axis=0).T.tolist(),
        "holdout_weight_cap_sensitivity": {"cap": cap,
            "candidate_minus_reference": np.average(deltas, weights=np.minimum(hold_w, cap), axis=0).tolist()},
        "calibration": {"candidate": calibration(y, p, w), "reference": calibration(y, np.full(len(y), baseline), w)},
        "candidate_discrimination": {"weighted_roc_auc": roc_auc_score(y, p, sample_weight=w),
                                     "weighted_average_precision": average_precision_score(y, p, sample_weight=w)},
        "limitations": ["Conditional on the frozen marginal censoring fit and fitted models",
                        "Recorded repair proxy, 48 anonymized steps", "Does not replace five-interval release gates"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--approval-sha256")
    parser.add_argument("--train-dir", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        approval = approved_manifest(args.approval, args.approval_sha256)
        if args.train_dir is None or args.report is None:
            raise ValueError("Supply the authenticated original train directory and a new ignored report path.")
        _ignored_output(args.report)
        if args.report.exists():
            raise FileExistsError(args.report)
        source = args.train_dir.resolve()
        for name in ("train_operational_readouts.csv", "train_tte.csv"):
            path = source / name
            if path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1:
                raise PermissionError("Use the original standalone training files, without aliases.")
        from src.prediction.scania.train_survival_random_landmark import load_random_landmark_cohort
        processed = ROOT / "data/processed"
        cohort = load_random_landmark_cohort(source, processed / "scania_audit.json",
            processed / "scania_training_manifest/train_original_observation_manifest.csv", seed=SEED)
        ledger = processed / "scania_train_only_comparison/approval_ledger"
        _ignored_output(ledger)
        ledger.mkdir(parents=True, exist_ok=True)
        receipt = ledger / (args.approval_sha256.lower() + ".json")
        with receipt.open("x", encoding="utf-8") as stream:
            json.dump({"status": "RESERVED_BEFORE_FITTING", "approval_sha256": args.approval_sha256.lower(),
                       "specification": SPEC, "report_name": args.report.name}, stream, indent=2)
        result = compare(cohort, approval)
        result["approval_sha256"] = args.approval_sha256.lower()
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(result["status"], args.report)


if __name__ == "__main__":
    main()
