"""Internal-holdout calibration diagnostics and vehicle-level bootstrap intervals.

This module evaluates the already-fitted SCANIA survival models. It does not
refit models, alter source data, open official validation/test partitions, or
claim physical remaining useful life.

Bootstrap scope is conditional on the fitted models and the fixed train-fit
censoring distribution: only internal-holdout vehicles are resampled.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .rul_data import load_landmark_cohort
from .survival import (
    CoxPHModel,
    WeibullAFTModel,
    kaplan_meier,
    survival_at,
)
from .train_survival import _preprocess


ROOT = Path(__file__).resolve().parents[3]
MIN_CENSOR_SURVIVAL = 0.05


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _latest_run(root: Path) -> Path:
    candidates = [
        path for path in root.iterdir()
        if path.is_dir()
        and (path / "survival_report.json").is_file()
        and (path / "survival_parameters.npz").is_file()
    ] if root.is_dir() else []
    if not candidates:
        raise FileNotFoundError(f"No complete SCANIA survival run found under {root}")
    return sorted(candidates, key=lambda path: path.name)[-1]


def _validate_training_artifacts(run_dir: Path, report: dict) -> Path:
    model_path = run_dir / "survival_parameters.npz"
    expected = report.get("artifacts", {})
    checks = {
        "survival_parameters.npz": model_path,
        "train_survival.py": Path(__file__).with_name("train_survival.py"),
        "survival.py": Path(__file__).with_name("survival.py"),
        "rul_data.py": Path(__file__).with_name("rul_data.py"),
    }
    optional_checks = {
        "train_survival_random_landmark.py": Path(__file__).with_name(
            "train_survival_random_landmark.py"
        ),
    }
    for name, path in optional_checks.items():
        if name in expected:
            checks[name] = path

    for name, path in checks.items():
        if not path.is_file() or name not in expected:
            raise FileNotFoundError(f"Missing artifact or recorded hash: {name}")
        if _sha256(path) != expected[name]:
            raise ValueError(
                f"SHA-256 mismatch for {name}; use the exact code/artifacts "
                "from the original training run"
            )
    return model_path


def _fast_concordance_index(durations, events, risk_scores):
    """Harrell C using a Fenwick tree; matches the project's tie convention."""
    durations = np.asarray(durations, dtype=np.float64)
    events = np.asarray(events, dtype=np.uint8)
    risk = np.asarray(risk_scores, dtype=np.float64)
    if (
        durations.ndim != 1
        or events.shape != durations.shape
        or risk.shape != durations.shape
        or not np.isfinite(durations).all()
        or not np.isfinite(risk).all()
    ):
        raise ValueError("Invalid arrays for concordance index")
    if not np.isin(events, [0, 1]).all():
        raise ValueError("events must contain only 0/1")

    unique_risk = np.unique(risk)
    ranks = np.searchsorted(unique_risk, risk) + 1
    tree = np.zeros(len(unique_risk) + 1, dtype=np.int64)

    def prefix_sum(index: int) -> int:
        result = 0
        while index > 0:
            result += int(tree[index])
            index -= index & -index
        return result

    def add(index: int) -> None:
        while index < len(tree):
            tree[index] += 1
            index += index & -index

    order = np.argsort(-durations, kind="mergesort")
    concordant = 0.0
    comparable = 0
    later_count = 0
    position = 0
    while position < len(order):
        current_time = durations[order[position]]
        end = position + 1
        while end < len(order) and durations[order[end]] == current_time:
            end += 1
        group = order[position:end]

        for index in group[events[group] == 1]:
            rank = int(ranks[index])
            less = prefix_sum(rank - 1)
            less_or_equal = prefix_sum(rank)
            equal = less_or_equal - less
            concordant += less + 0.5 * equal
            comparable += later_count

        for index in group:
            add(int(ranks[index]))
            later_count += 1
        position = end

    if comparable == 0:
        return None
    return float(concordant / comparable)


def _ipcw_arrays(durations, events, censor_curve, horizon, minimum=MIN_CENSOR_SURVIVAL):
    """Known horizon outcomes and IPCW weights using train-fit censoring only."""
    durations = np.asarray(durations, dtype=np.float64)
    events = np.asarray(events, dtype=np.uint8)
    g_horizon = survival_at(censor_curve, float(horizon))
    if g_horizon < minimum:
        return None

    weights = np.zeros(len(durations), dtype=np.float64)
    outcomes = np.zeros(len(durations), dtype=np.float64)
    known_survivor = durations > horizon
    known_event = (events == 1) & (durations <= horizon)

    weights[known_survivor] = 1.0 / g_horizon
    outcomes[known_survivor] = 1.0

    for index in np.flatnonzero(known_event):
        g_before = survival_at(
            censor_curve, float(durations[index]), left_limit=True
        )
        if g_before >= minimum:
            weights[index] = 1.0 / g_before

    if not np.any(weights > 0):
        return None
    return weights, outcomes


def _ibs_from_weights(predicted_survival, weights, outcomes, horizons, indices=None):
    """Trapezoidal IPCW IBS from precomputed weights; supports bootstrap rows."""
    scores = []
    supported_horizons = []
    for column, horizon in enumerate(horizons):
        w = weights[:, column] if indices is None else weights[indices, column]
        if not np.any(w > 0):
            continue
        p = (
            predicted_survival[:, column]
            if indices is None else predicted_survival[indices, column]
        )
        y = outcomes[:, column] if indices is None else outcomes[indices, column]
        score = float(np.average((y - p) ** 2, weights=w))
        scores.append(score)
        supported_horizons.append(float(horizon))

    if len(scores) < 2:
        return None
    span = supported_horizons[-1] - supported_horizons[0]
    if span <= 0:
        return None
    return float(np.trapezoid(scores, supported_horizons) / span)


def _calibration_summary(prediction, weights, outcomes, horizon, n_bins=5):
    valid = np.flatnonzero(weights > 0)
    if not len(valid):
        return {"horizon": float(horizon), "status": "NO_IPCW_SUPPORTED_ROWS"}

    w = weights[valid]
    p = prediction[valid]
    y = outcomes[valid]
    total_weight = float(w.sum())
    predicted_mean = float(np.average(p, weights=w))
    observed_mean = float(np.average(y, weights=w))

    if np.unique(p).size <= 1:
        groups = [valid]
    else:
        order = valid[np.argsort(prediction[valid], kind="mergesort")]
        groups = [group for group in np.array_split(order, min(n_bins, len(order))) if len(group)]

    bins = []
    weighted_absolute_gap = 0.0
    for number, group in enumerate(groups, start=1):
        group_weights = weights[group]
        weight_sum = float(group_weights.sum())
        bin_predicted = float(np.average(prediction[group], weights=group_weights))
        bin_observed = float(np.average(outcomes[group], weights=group_weights))
        gap = bin_predicted - bin_observed
        weighted_absolute_gap += weight_sum * abs(gap)
        bins.append({
            "bin": number,
            "rows": int(len(group)),
            "weight_sum": weight_sum,
            "mean_predicted_survival": bin_predicted,
            "ipcw_observed_survival": bin_observed,
            "predicted_minus_observed": float(gap),
        })

    return {
        "horizon": float(horizon),
        "status": "DIAGNOSTIC_ONLY_NOT_RECALIBRATED",
        "rows_with_known_horizon_status": int(len(valid)),
        "predicted_survival_weighted_mean": predicted_mean,
        "ipcw_observed_survival_weighted_mean": observed_mean,
        "calibration_in_the_large_gap": float(predicted_mean - observed_mean),
        "ipcw_weighted_absolute_calibration_error": float(
            weighted_absolute_gap / total_weight
        ),
        "bins": bins,
    }



def _calibration_bin_labels(prediction, weights, n_bins=5):
    """Freeze full-holdout quantile bins for conditional bootstrap diagnostics."""
    prediction = np.asarray(prediction, dtype=np.float64)
    weights = np.asarray(weights, dtype=np.float64)
    if prediction.ndim != 1 or weights.shape != prediction.shape:
        raise ValueError("prediction and weights must be aligned 1-D arrays")
    labels = np.full(len(prediction), -1, dtype=np.int16)
    valid = np.flatnonzero(weights > 0)
    if not len(valid):
        return labels
    if np.unique(prediction[valid]).size <= 1:
        groups = [valid]
    else:
        order = valid[np.argsort(prediction[valid], kind="mergesort")]
        groups = [
            group for group in np.array_split(order, min(n_bins, len(order)))
            if len(group)
        ]
    for bin_index, group in enumerate(groups):
        labels[group] = bin_index
    return labels


def _calibration_gap(prediction, weights, outcomes, indices=None):
    """IPCW weighted mean prediction-minus-observation gap."""
    if indices is None:
        indices = np.arange(len(prediction), dtype=np.int64)
    else:
        indices = np.asarray(indices, dtype=np.int64)
    selected_weights = weights[indices]
    if not np.any(selected_weights > 0):
        return None
    predicted = float(np.average(prediction[indices], weights=selected_weights))
    observed = float(np.average(outcomes[indices], weights=selected_weights))
    return predicted - observed


def _calibration_bin_gaps(prediction, weights, outcomes, labels, indices=None):
    """Per-bin IPCW calibration gaps; repeated indices retain bootstrap multiplicity."""
    if indices is None:
        indices = np.arange(len(prediction), dtype=np.int64)
    else:
        indices = np.asarray(indices, dtype=np.int64)
    bin_numbers = sorted(int(value) + 1 for value in np.unique(labels) if value >= 0)
    gaps = {}
    for bin_number in bin_numbers:
        selected = indices[labels[indices] == (bin_number - 1)]
        if not len(selected):
            gaps[bin_number] = None
            continue
        selected_weights = weights[selected]
        if not np.any(selected_weights > 0):
            gaps[bin_number] = None
            continue
        predicted = float(np.average(
            prediction[selected], weights=selected_weights
        ))
        observed = float(np.average(
            outcomes[selected], weights=selected_weights
        ))
        gaps[bin_number] = predicted - observed
    return gaps


def _bootstrap_summary(point, samples):
    values = np.asarray([value for value in samples if value is not None], dtype=np.float64)
    if len(values) < 20:
        return {
            "point_estimate": point,
            "valid_replicates": int(len(values)),
            "percentile_95_ci": None,
            "status": "INSUFFICIENT_VALID_BOOTSTRAP_REPLICATES",
        }
    low, high = np.quantile(values, [0.025, 0.975])
    return {
        "point_estimate": point,
        "bootstrap_median": float(np.median(values)),
        "valid_replicates": int(len(values)),
        "percentile_95_ci": [float(low), float(high)],
        "status": "ESTIMATED",
    }


def run(args):
    started = time.perf_counter()
    run_dir = (
        Path(args.run_dir).expanduser().resolve()
        if args.run_dir else _latest_run(ROOT / "data/processed/scania_rul_v1")
    )
    report_path = run_dir / "survival_report.json"
    if not report_path.is_file():
        raise FileNotFoundError(report_path)
    training_report = json.loads(report_path.read_text(encoding="utf-8"))
    if training_report.get("schema") != "scania-time-to-recorded-repair-v1":
        raise ValueError("Unexpected SCANIA survival report schema")
    if training_report.get("status") != "LOCAL_TRAINING_COMPLETED_PENDING_REVIEW":
        raise ValueError("Training report is not in the expected completed state")

    model_path = _validate_training_artifacts(run_dir, training_report)
    cohort = load_landmark_cohort(
        Path(args.data_dir).expanduser().resolve(),
        Path(args.audit).expanduser().resolve(),
        Path(args.manifest).expanduser().resolve(),
    )

    train_mask = cohort.partitions == "train_fit"
    hold_mask = cohort.partitions == "internal_holdout"
    if int(train_mask.sum()) != 18_869 or int(hold_mask.sum()) != 4_681:
        raise ValueError("Unexpected vehicle split; refusing to continue")
    if training_report["cohort"]["source_sha256"] != cohort.audit["source_sha256"]:
        raise ValueError("Authenticated source hashes differ from the training report")

    x_train, x_hold, preprocessing = _preprocess(
        cohort.features[train_mask],
        cohort.landmark_times[train_mask],
        cohort.features[hold_mask],
        cohort.landmark_times[hold_mask],
    )
    t_train, e_train = cohort.durations[train_mask], cohort.events[train_mask]
    t_hold, e_hold = cohort.durations[hold_mask], cohort.events[hold_mask]

    with np.load(model_path, allow_pickle=False) as saved:
        for key, current in (
            ("sensor_medians", preprocessing["sensor_medians"]),
            ("means", preprocessing["means"]),
            ("scales", preprocessing["scales"]),
        ):
            if not np.allclose(saved[key], current, rtol=0.0, atol=1e-12):
                raise ValueError(f"Reconstructed preprocessing does not match saved {key}")

        cox_report = training_report["models"]["cox_ph"]
        aft_report = training_report["models"]["weibull_aft"]
        cox = CoxPHModel(
            coefficients=saved["cox_coefficients"].copy(),
            baseline_times=saved["cox_baseline_times"].copy(),
            baseline_cumulative_hazard=saved["cox_baseline_cumulative_hazard"].copy(),
            l2=float(cox_report["l2"]),
            converged=bool(cox_report["converged"]),
            iterations=int(cox_report["iterations"]),
        )
        aft = WeibullAFTModel(
            coefficients=saved["aft_coefficients"].copy(),
            log_scale_intercept=float(saved["aft_log_scale_intercept"][0]),
            shape=float(saved["aft_shape"][0]),
            l2=float(aft_report["l2"]),
            converged=bool(aft_report["converged"]),
            iterations=int(aft_report["iterations"]),
        )

    raw_horizons = np.asarray(training_report["evaluation"]["horizons"], dtype=np.float64)
    horizons = np.unique(np.round(raw_horizons, decimals=8))
    horizons = horizons[np.isfinite(horizons) & (horizons > 0)]
    if len(horizons) < 2:
        raise ValueError("Insufficient unique positive evaluation horizons")

    train_km = kaplan_meier(t_train, e_train)
    censor_km = kaplan_meier(t_train, 1 - e_train)
    km_survival = np.asarray(
        [survival_at(train_km, float(horizon)) for horizon in horizons],
        dtype=np.float64,
    )
    predictions = {
        "kaplan_meier": np.repeat(km_survival[None, :], int(hold_mask.sum()), axis=0),
        "cox_ph": cox.predict_survival(x_hold, horizons),
        "weibull_aft": aft.predict_survival(x_hold, horizons),
    }
    risks = {
        "kaplan_meier": np.zeros(len(t_hold), dtype=np.float64),
        "cox_ph": cox.risk_score(x_hold),
        "weibull_aft": -aft.predict_quantile(x_hold, 0.50),
    }

    weights = np.zeros((len(t_hold), len(horizons)), dtype=np.float64)
    outcomes = np.zeros_like(weights)
    for column, horizon in enumerate(horizons):
        values = _ipcw_arrays(t_hold, e_hold, censor_km, float(horizon))
        if values is not None:
            weights[:, column], outcomes[:, column] = values

    rng = np.random.default_rng(args.seed)
    bootstrap_indices = [
        rng.integers(0, len(t_hold), size=len(t_hold))
        for _ in range(args.bootstrap_replicates)
    ]

    calibration_columns = sorted(set(
        int(round(position))
        for position in np.linspace(0, len(horizons) - 1, num=min(3, len(horizons)))
    ))
    results = {}
    model_bootstrap_values = {}
    for model_name, prediction in predictions.items():
        c_point = _fast_concordance_index(t_hold, e_hold, risks[model_name])
        ibs_point = _ibs_from_weights(prediction, weights, outcomes, horizons)
        c_boot = []
        ibs_boot = []
        for indices in bootstrap_indices:
            c_boot.append(_fast_concordance_index(
                t_hold[indices], e_hold[indices], risks[model_name][indices]
            ))
            ibs_boot.append(_ibs_from_weights(
                prediction, weights, outcomes, horizons, indices
            ))
        model_bootstrap_values[model_name] = {
            "c_index": c_boot,
            "ibs": ibs_boot,
        }

        calibration = []
        for column in calibration_columns:
            if not np.any(weights[:, column] > 0):
                continue
            horizon_prediction = prediction[:, column]
            horizon_weights = weights[:, column]
            horizon_outcomes = outcomes[:, column]
            summary = _calibration_summary(
                horizon_prediction,
                horizon_weights,
                horizon_outcomes,
                float(horizons[column]),
            )
            labels = _calibration_bin_labels(
                horizon_prediction, horizon_weights, n_bins=5
            )
            point_bin_gaps = _calibration_bin_gaps(
                horizon_prediction, horizon_weights, horizon_outcomes, labels
            )
            overall_gap_samples = []
            bin_gap_samples = {
                bin_number: [] for bin_number in point_bin_gaps
            }
            for indices in bootstrap_indices:
                overall_gap_samples.append(_calibration_gap(
                    horizon_prediction, horizon_weights, horizon_outcomes, indices
                ))
                replicate_gaps = _calibration_bin_gaps(
                    horizon_prediction, horizon_weights, horizon_outcomes,
                    labels, indices
                )
                for bin_number in bin_gap_samples:
                    bin_gap_samples[bin_number].append(
                        replicate_gaps.get(bin_number)
                    )
            summary["calibration_in_the_large_gap_bootstrap"] = (
                _bootstrap_summary(
                    summary["calibration_in_the_large_gap"],
                    overall_gap_samples,
                )
            )
            summary["bin_bootstrap_intervals"] = [
                {
                    "bin": bin_number,
                    **_bootstrap_summary(
                        point_bin_gaps[bin_number],
                        bin_gap_samples[bin_number],
                    ),
                }
                for bin_number in sorted(point_bin_gaps)
            ]
            calibration.append(summary)

        results[model_name] = {
            "harrell_c_index": _bootstrap_summary(c_point, c_boot),
            "integrated_brier_score": _bootstrap_summary(ibs_point, ibs_boot),
            "calibration_diagnostics": calibration,
        }

    cox_c_point = results["cox_ph"]["harrell_c_index"]["point_estimate"]
    aft_c_point = results["weibull_aft"]["harrell_c_index"]["point_estimate"]
    cox_ibs_point = results["cox_ph"]["integrated_brier_score"]["point_estimate"]
    aft_ibs_point = results["weibull_aft"]["integrated_brier_score"]["point_estimate"]
    paired_c_differences = [
        aft_value - cox_value
        for aft_value, cox_value in zip(
            model_bootstrap_values["weibull_aft"]["c_index"],
            model_bootstrap_values["cox_ph"]["c_index"],
        )
        if aft_value is not None and cox_value is not None
    ]
    paired_ibs_differences = [
        cox_value - aft_value
        for cox_value, aft_value in zip(
            model_bootstrap_values["cox_ph"]["ibs"],
            model_bootstrap_values["weibull_aft"]["ibs"],
        )
        if cox_value is not None and aft_value is not None
    ]
    paired_c_summary = _bootstrap_summary(
        aft_c_point - cox_c_point, paired_c_differences
    )
    paired_c_summary["positive_difference_interpretation"] = (
        "positive values indicate a higher Harrell C-index for Weibull AFT"
    )
    paired_ibs_summary = _bootstrap_summary(
        cox_ibs_point - aft_ibs_point, paired_ibs_differences
    )
    paired_ibs_summary["positive_difference_interpretation"] = (
        "positive values indicate a lower (better) integrated Brier score for Cox PH"
    )
    paired_model_comparisons = {
        "weibull_minus_cox_harrell_c_index": paired_c_summary,
        "cox_minus_weibull_integrated_brier_score": paired_ibs_summary,
    }

    paired_calibration_comparison = []
    for column in calibration_columns:
        if not np.any(weights[:, column] > 0):
            continue
        cox_prediction = predictions["cox_ph"][:, column]
        aft_prediction = predictions["weibull_aft"][:, column]
        horizon_weights = weights[:, column]
        horizon_outcomes = outcomes[:, column]
        cox_gap = _calibration_gap(
            cox_prediction, horizon_weights, horizon_outcomes
        )
        aft_gap = _calibration_gap(
            aft_prediction, horizon_weights, horizon_outcomes
        )
        difference_samples = []
        for indices in bootstrap_indices:
            cox_replicate_gap = _calibration_gap(
                cox_prediction, horizon_weights, horizon_outcomes, indices
            )
            aft_replicate_gap = _calibration_gap(
                aft_prediction, horizon_weights, horizon_outcomes, indices
            )
            if cox_replicate_gap is not None and aft_replicate_gap is not None:
                difference_samples.append(aft_replicate_gap - cox_replicate_gap)
        paired_calibration_comparison.append({
            "horizon": float(horizons[column]),
            "difference_definition": "Weibull AFT calibration gap minus Cox PH calibration gap",
            "point_estimate": float(aft_gap - cox_gap),
            "positive_difference_interpretation": (
                "Weibull AFT has a more positive predicted-minus-observed "
                "survival gap than Cox PH"
            ),
            "bootstrap": _bootstrap_summary(
                aft_gap - cox_gap, difference_samples
            ),
        })

    report = {
        "schema": "scania-survival-uncertainty-audit-v1",
        "status": "INTERNAL_HOLDOUT_DIAGNOSTICS_COMPLETED_PENDING_REVIEW",
        "created_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"),
        "training_run": run_dir.name,
        "scope": {
            "evaluation_partition": "existing internal_holdout vehicle partition",
            "vehicles": int(hold_mask.sum()),
            "recorded_repair_events": int(e_hold.sum()),
            "right_censored": int((1 - e_hold).sum()),
            "official_validation_opened": False,
            "official_test_opened": False,
            "source_rows_modified": False,
            "synthetic_data_created": False,
            "bootstrap_unit": "vehicle",
            "bootstrap_method": "resample internal_holdout vehicles with replacement",
            "paired_model_comparison": "the same vehicle bootstrap indices are applied to Cox PH and Weibull AFT in every replicate",
            "calibration_bin_bootstrap": "quantile-bin assignments are fixed from the full internal_holdout predictions; bootstrap intervals are conditional on these bins",
            "bootstrap_replicates_requested": int(args.bootstrap_replicates),
            "bootstrap_seed": int(args.seed),
            "uncertainty_scope": (
                "Conditional on the already-fitted models and fixed train_fit "
                "censoring distribution; does not include model-refitting uncertainty."
            ),
            "calibration_scope": (
                "IPCW calibration diagnostics on internal_holdout only; no "
                "recalibration transform is fitted or applied."
            ),
        },
        "horizons": {
            "original_count": int(len(raw_horizons)),
            "unique_after_rounding_count": int(len(horizons)),
            "rounding_decimals": 8,
            "time_unit": "original anonymized SCANIA time-step units",
            "values": horizons.tolist(),
        },
        "models": results,
        "paired_model_comparisons": paired_model_comparisons,
        "paired_calibration_comparison": paired_calibration_comparison,
        "limitations": [
            "The endpoint is time to recorded Component X repair or right-censoring, not verified physical failure time.",
            "This terminal-landmark retrospective experiment is not a validated arbitrary-time online RUL protocol.",
            "The internal holdout is not independent external validation.",
            "Bootstrap intervals quantify holdout sampling variability conditional on fitted models; they are not full training-procedure uncertainty intervals.",
            "Calibration summaries are diagnostics only and do not establish calibrated individual prediction intervals.",
            "Calibration-bin bootstrap intervals condition on quantile-bin assignments defined from the full internal holdout predictions.",
            "Paired model differences are conditional on the already-fitted models and fixed train-fit censoring distribution.",
            "No anonymized time-step conversion to hours or days is made.",
        ],
        "runtime_seconds": round(time.perf_counter() - started, 3),
    }

    output_path = run_dir / "survival_uncertainty_report.json"
    output_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("SURVIVAL_UNCERTAINTY_REPORT", output_path, flush=True)
    print(json.dumps({
        "status": report["status"],
        "training_run": report["training_run"],
        "horizons": report["horizons"],
        "models": {
            name: {
                "c_index": value["harrell_c_index"],
                "ibs": value["integrated_brier_score"],
                "calibration_horizons": [
                    item["horizon"] for item in value["calibration_diagnostics"]
                ],
            }
            for name, value in results.items()
        },
        "paired_model_comparisons": paired_model_comparisons,
        "paired_calibration_comparison": paired_calibration_comparison,
        "runtime_seconds": report["runtime_seconds"],
    }, indent=2), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Bootstrap and calibration diagnostics for the existing SCANIA survival run"
    )
    parser.add_argument("--run-dir", default=None)
    parser.add_argument(
        "--data-dir",
        default=str(Path.home() / "Documents" / "2024-34-2" / "data"),
    )
    parser.add_argument("--audit", default=str(ROOT / "data/processed/scania_audit.json"))
    parser.add_argument(
        "--manifest",
        default=str(ROOT / "data/processed/scania_training_manifest/train_original_observation_manifest.csv"),
    )
    parser.add_argument("--bootstrap-replicates", type=int, default=500)
    parser.add_argument("--seed", type=int, default=20261216)
    args = parser.parse_args()
    if args.bootstrap_replicates < 20:
        parser.error("--bootstrap-replicates must be at least 20")
    run(args)


if __name__ == "__main__":
    main()
