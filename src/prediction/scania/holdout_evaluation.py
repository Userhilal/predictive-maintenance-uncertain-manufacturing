"""Complete the internal-holdout evaluation of the existing C1 and survival packages.

Nothing is fitted except the age-only baseline, which uses train_fit rows. The run stops
unless it first reproduces the recorded C1 and survival figures. Official Validation and
Test files are never opened.

Choices written before the results were seen:
- Review capacities 1, 2, 5, 10 and 20 percent, on one hash-selected readout per vehicle.
- Survival horizons 24, 48, 96 and 150 steps, five equal-size risk groups for calibration.
- Vehicle bootstrap, 300 replicates, 95% percentile intervals.
"""
import argparse
import csv
import json
import shutil
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score

from src.registry import checked_bytes

from . import c1_rebuild as c1
from .interval_calibration import _preprocess_from_artifact
from .curves import survival_curves
from .rul_data import sha256_file
from .survival import concordance_index, integrated_brier_score, ipcw_brier_score, kaplan_meier, survival_at
from .train_survival_random_landmark import _selection_key

TTE_SHA256 = "d8c2379ed7c95a575dd869730b2b3b96d660317f49e57de300518ff3b08d53a5"
CAPACITIES = (0.01, 0.02, 0.05, 0.10, 0.20)
HORIZONS = (24.0, 48.0, 96.0, 150.0)
GROUPS, REPLICATES, SEED = 5, 300, 42
OUTPUT = c1.ROOT / "docs/modeling/scania_holdout_evaluation.json"


def percentile(values):
    return [round(float(v), 4) for v in np.quantile(values, (0.025, 0.975))]


def one_readout_per_vehicle(vehicles):
    """The same label-free selection as the C1 review policy."""
    chosen, position = {}, {}
    for i, vehicle in enumerate(vehicles.tolist()):
        position[vehicle] = position.get(vehicle, 0) + 1
        key = c1.digest_order(c1.LANDMARK_SEED, vehicle, position[vehicle])
        if vehicle not in chosen or key < chosen[vehicle][0]:
            chosen[vehicle] = (key, i)
    return np.array([i for _, i in chosen.values()])


def review_capacity(label, score):
    """Workload and capture when the highest scores are reviewed. Censored outcomes stay unknown."""
    order, rows = np.argsort(-score, kind="stable"), []
    repairs, known = int((label == 1).sum()), int((label >= 0).sum())
    for share in CAPACITIES:
        top = label[order[:int(np.ceil(share * len(label)))]]
        hits, resolved = int((top == 1).sum()), int((top >= 0).sum())
        rows.append({
            "reviewed_share": share, "vehicles_reviewed": len(top), "outcome_unknown": len(top) - resolved,
            "repairs_found": hits, "repairs_total": repairs,
            "capture": round(hits / repairs, 4), "capture_95ci": c1.wilson(hits, repairs),
            "precision_known": round(hits / max(1, resolved), 4), "precision_95ci": c1.wilson(hits, resolved),
            "reviews_per_repair_found": round(len(top) / hits, 1) if hits else None,
            "lift": round(hits / max(1, resolved) / (repairs / known), 2)})
    return rows


def dynamic_auc(durations, events, risk, censoring, horizon):
    """Cumulative/dynamic AUC with inverse probability of censoring weights."""
    case, control = (events == 1) & (durations <= horizon), durations > horizon
    weight = np.array([1 / survival_at(censoring, t, left_limit=True) for t in durations[case]])
    controls = np.sort(risk[control])
    below = np.searchsorted(controls, risk[case], "left")
    ties = np.searchsorted(controls, risk[case], "right") - below
    return float(np.sum(weight * (below + ties / 2)) / (weight.sum() * len(controls)))


def grouped_nll(durations, events, curve, edges):
    """Mean negative log likelihood after grouping time at the given edges.

    It needs only survival probabilities, so Cox, Weibull and Kaplan-Meier are comparable.
    """
    padded = np.column_stack([np.ones(len(curve)), curve])
    position = np.searchsorted(edges, durations, side="left")  # first edge at or after the time
    row, last = np.arange(len(durations)), len(edges)
    beyond = position == last
    after = padded[row, np.minimum(position + 1, last)]
    inside = padded[row, position] - after
    # A censored vehicle is only known to have survived the last edge before its follow-up ended.
    likelihood = np.where((events == 1) & ~beyond, inside, padded[row, position])
    return float(-np.mean(np.log(np.maximum(likelihood, 1e-12))))


def evaluate_c1(package, keys, x, holdout, label, previous):
    model = joblib.load(BytesIO(checked_bytes(package / "c1.joblib", json.loads(
        (package / "package.json").read_text(encoding="utf-8"))["files"]["c1.joblib"])))
    held = np.flatnonzero(holdout)
    score = c1.scores(model, x, keys[:, 1], previous, held)
    vehicles, target = keys[held, 0].astype(int), label[held]
    known = target >= 0
    measured, _ = c1.holdout_metrics(vehicles[known], target[known], score[known])
    if any(abs(measured[name] - value) > 1e-6 for name, value in c1.RECORDED.items()):
        raise ValueError("The C1 package does not reproduce its recorded holdout metrics.")

    fit = np.flatnonzero(~holdout & (label >= 0))
    edges = np.unique(np.quantile(keys[fit, 1], np.linspace(0, 1, 21)))[1:-1]
    bins = np.digitize(keys[fit, 1], edges)
    rate = np.bincount(bins, label[fit]) / np.bincount(bins)
    age = rate[np.digitize(keys[held, 1], edges)]

    ids, inverse, counts = np.unique(vehicles[known], return_inverse=True, return_counts=True)
    y, weight = target[known], 1 / counts[inverse]
    columns = {"c1": score[known], "age_only": age[known]}

    def pair(multiplicity=None):
        w = weight if multiplicity is None else weight * multiplicity[inverse]
        return {name: (average_precision_score(y, s, sample_weight=w), roc_auc_score(y, s, sample_weight=w))
                for name, s in columns.items()}

    point, rng = pair(), np.random.default_rng(SEED)
    draws = joblib.Parallel(n_jobs=4, prefer="threads")(
        joblib.delayed(pair)(np.bincount(rng.integers(0, len(ids), len(ids)), minlength=len(ids)))
        for _ in range(REPLICATES))
    ranking = {name: {metric: {"value": round(float(point[name][k]), 4),
                               "95ci": percentile([d[name][k] for d in draws])}
                      for k, metric in enumerate(("vehicle_ap", "vehicle_roc_auc"))} for name in columns}
    ranking["c1_minus_age_only_ap_95ci"] = percentile([d["c1"][0] - d["age_only"][0] for d in draws])
    ranking["no_feature_ap"] = round(float(np.average(y, weights=weight)), 4)

    precision, recall, _ = precision_recall_curve(y, score[known], sample_weight=weight)
    grid = np.linspace(0, 1, 51)
    curve = np.interp(grid, recall[::-1], precision[::-1])
    chosen = one_readout_per_vehicle(vehicles)
    return {
        "vehicles": len(np.unique(vehicles)), "readouts": len(held),
        "readouts_with_known_outcome": int(known.sum()), "ranking": ranking,
        "precision_recall_curve": {"weighting": "each vehicle counts once", "recall": grid.round(2).tolist(),
                                   "precision": curve.round(4).tolist()},
        "review_capacity": {
            "design": "One hash-selected readout per held-out vehicle",
            "vehicles": len(chosen), "outcome_unknown": int((target[chosen] < 0).sum()),
            "c1": review_capacity(target[chosen], score[chosen]),
            "age_only": review_capacity(target[chosen], age[chosen])},
        "censoring": "Readouts whose follow-up ended before 48 steps have no known outcome. They are left out "
                     "of precision and capture, and counted in the review workload.",
    }


def evaluate_survival(run, keys, x, holdout, tte):
    report = json.loads((run / "survival_report.json").read_text(encoding="utf-8"))
    archive = checked_bytes(run / "survival_parameters.npz", report["artifacts"]["survival_parameters.npz"])
    with np.load(BytesIO(archive)) as stored:
        params = {name: stored[name] for name in stored.files}
    seed, chosen, position = int(params["landmark_selection_seed"][0]), {}, {}
    for i, vehicle in enumerate(keys[:, 0].astype(int).tolist()):
        position[vehicle] = position.get(vehicle, 0) + 1
        key = _selection_key(seed, str(vehicle), position[vehicle])
        if vehicle not in chosen or key < chosen[vehicle][0]:
            chosen[vehicle] = (key, i)
    rows = np.array([i for _, i in chosen.values()])
    endpoint = np.array([tte[vehicle] for vehicle in chosen])
    durations, events, held = endpoint[:, 0] - keys[rows, 1], endpoint[:, 1].astype(int), holdout[rows]
    order = np.argsort(rows[held])
    kept = rows[held][order]
    t, e = durations[held][order], events[held][order]
    matrix, _ = _preprocess_from_artifact(np.asarray(x[kept]), keys[kept, 1], params)
    censoring = kaplan_meier(durations[~held], 1 - events[~held])

    def predict(times):
        times = np.asarray(times, dtype=float)
        km = np.searchsorted(params["km_times"], times, side="right") - 1
        reference = np.where(km < 0, 1, params["km_survival"][np.maximum(km, 0)])
        return {**survival_curves(matrix, params, times),
                "kaplan_meier": np.repeat(reference[None], len(t), axis=0)}

    shape = float(params["aft_shape"][0])
    scale = np.exp(np.clip(params["aft_log_scale_intercept"][0] + matrix @ params["aft_coefficients"], -50, 50))
    risk = {"cox_ph": matrix @ params["cox_coefficients"], "weibull_aft": -np.log(scale)}
    grid = np.array(report["evaluation"]["horizons"])
    curves, at_horizons = predict(grid), predict(HORIZONS)
    rng = np.random.default_rng(SEED)
    samples = [rng.integers(0, len(t), len(t)) for _ in range(REPLICATES)]
    models = {}
    for name in curves:
        recorded = report["evaluation"]["metrics"][name]
        brier = integrated_brier_score(t, e, curves[name], durations[~held], events[~held], grid)["ibs"]
        c_index = concordance_index(t, e, risk[name]) if name in risk else 0.5
        if abs(brier - recorded["integrated_brier_score"]) > 1e-9 or abs(c_index - recorded["harrell_c_index"]) > 1e-9:
            raise ValueError(f"{name} does not reproduce its recorded holdout metrics.")
        nll = grouped_nll(t, e, curves[name], grid)
        models[name] = {
            "c_index": {"value": round(c_index, 4), "95ci": percentile(
                [concordance_index(t[s], e[s], risk[name][s]) for s in samples]) if name in risk else None},
            "integrated_brier_score": round(brier, 5), "grouped_nll": round(nll, 5),
            "grouped_nll_gain_over_kaplan_meier_95ci": percentile(
                [grouped_nll(t[s], e[s], curves["kaplan_meier"][s], grid)
                 - grouped_nll(t[s], e[s], curves[name][s], grid) for s in samples]) if name in risk else None,
            "by_horizon": []}
        for j, horizon in enumerate(HORIZONS):
            predicted = 1 - at_horizons[name][:, j]
            entry = {"horizon": horizon, "brier": round(ipcw_brier_score(
                         t, e, 1 - predicted, durations[~held], events[~held], horizon), 5),
                     "mean_predicted": round(float(predicted.mean()), 4),
                     "observed": round(1 - survival_at(kaplan_meier(t, e), horizon), 4)}
            if name in risk:
                entry["dynamic_auc"] = round(dynamic_auc(t, e, risk[name], censoring, horizon), 4)
                entry["dynamic_auc_95ci"] = percentile(
                    [dynamic_auc(t[s], e[s], risk[name][s], censoring, horizon) for s in samples])
                entry["risk_groups"] = [
                    {"vehicles": len(group), "predicted": round(float(predicted[group].mean()), 4),
                     "observed": round(1 - survival_at(kaplan_meier(t[group], e[group]), horizon), 4)}
                    for group in np.array_split(np.argsort(predicted, kind="stable"), GROUPS)]
            models[name]["by_horizon"].append(entry)
    # The exact likelihood has no floor, so one absurd extrapolation is enough to ruin it.
    log_time = np.log(t / scale)
    density = np.log(shape) - np.log(t) + shape * log_time
    loss = np.exp(shape * log_time) - np.where(e == 1, density, 0)
    far = (np.abs(matrix[:, :106]) > 10).any(axis=1)
    return {
        "vehicles": len(t), "events": int(e.sum()), "horizons": list(HORIZONS), "models": models,
        "weibull_exact_nll": {
            "all_vehicles": float(loss.mean()), "vehicles_with_an_input_beyond_10_sd": int(far.sum()),
            "within_10_sd": round(float(loss[~far].mean()), 5),
            "vehicles_with_loss_above_100": int((loss > 100).sum()),
            "of_which_beyond_10_sd": int((far & (loss > 100)).sum()),
            "reading": "Linear extrapolation breaks down on extreme sensor values. The application warns on them."},
        "grouped_nll_floor": "Likelihood is floored at 1e-12, which caps the penalty of such a vehicle at 27.6",
        "grouped_nll_edges": "The 25 horizons of the recorded survival report",
        "observed_curve": "Kaplan-Meier on the held-out vehicles",
    }


def run(source=c1.SOURCE, output=OUTPUT):
    registry = json.loads((c1.ROOT / "configs/model_registry.json").read_text(encoding="utf-8"))
    package = max(p for p in c1.OUTPUT.iterdir() if (p / "package.json").is_file())
    if sha256_file(package / "package.json") not in json.dumps(registry):
        raise ValueError("The newest C1 package is not the registered one.")
    survival = next((c1.PROCESSED / "scania_rul_random_landmark_v1").iterdir())
    if sha256_file(survival / "survival_report.json") not in json.dumps(registry):
        raise ValueError("The survival report is not the registered one.")
    for path, pin in ((source / "train_operational_readouts.csv", c1.PINS["train_operational_readouts.csv"]),
                      (c1.MANIFEST, c1.PINS[c1.MANIFEST.name]), (source / "train_tte.csv", TTE_SHA256)):
        if sha256_file(path) != pin:
            raise ValueError(f"Source fingerprint mismatch: {path.name}")
    with (source / "train_tte.csv").open(encoding="utf-8-sig", newline="") as stream:
        tte = {int(r["vehicle_id"]): (float(r["length_of_study_time_step"]), int(r["in_study_repair"]))
               for r in csv.DictReader(stream)}
    work = c1.OUTPUT / f"evaluation_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    work.mkdir()
    try:
        c1.ingest(source, work)
        x, keys = np.load(work / "x.npy", mmap_mode="r"), np.load(work / "keys.npy")
        holdout, label, previous = c1.align(keys)
        report = {
            "schema": "scania-holdout-evaluation-v1", "status": "INTERNAL_RESEARCH_ONLY",
            "partition": "internal_holdout of the original training file", "unit": "anonymized time steps",
            "c1_package_sha256": sha256_file(package / "package.json"),
            "survival_report_sha256": sha256_file(survival / "survival_report.json"),
            "official_validation_opened": False, "official_test_opened": False,
            "bootstrap": {"unit": "vehicle", "replicates": REPLICATES, "seed": SEED},
            "c1": evaluate_c1(package, keys, x, holdout, label, previous),
            "survival": evaluate_survival(survival, keys, x, holdout, tte),
        }
        del x
    finally:
        shutil.rmtree(work, ignore_errors=True)
    output.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=c1.SOURCE)
    result = run(parser.parse_args().source)
    print(json.dumps({k: v for k, v in result["c1"].items() if k != "precision_recall_curve"}))
    print(json.dumps(result["survival"]))
