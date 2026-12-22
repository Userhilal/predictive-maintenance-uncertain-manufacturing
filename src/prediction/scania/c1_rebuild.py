"""Rebuild the documented S6 48-step classifier (C1) whose local artifact is absent.

The recipe, row order and vehicle split are those of docs/modeling/scania_s5_s11.md.
Nothing is re-tuned: the run fails unless it reproduces the recorded holdout metrics.
Arrays live on disk so that the fit stays within a modest memory budget.
Official Validation and Test files are never opened.
"""
import argparse
import csv
import hashlib
import io
import json
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np

from . import temporal
from .rul_data import sha256_file

ROOT = Path(__file__).resolve().parents[3]
PROCESSED = ROOT / "data/processed"
SOURCE = Path.home() / "Documents/2024-34-2/data"
MANIFEST = PROCESSED / "scania_training_manifest/train_original_observation_manifest.csv"
OUTPUT = PROCESSED / "scania_c1_v1"
ROWS, SENSORS, FEATURES = 1_122_452, 105, 320
PINS = {
    "train_operational_readouts.csv": "e01cb0bd87dfab4c9dbad215d51d81282fc0d413be96d6f819ea872fb7a3c715",
    "train_specifications.csv": "47cc9a67aee19d5e2ee8620fe8e467490b2125bacc7787ce781ce9f3c1f0c38f",
    MANIFEST.name: "e4265f5f315b10d32f0176285ab920af4f8940f0bd6893e3e25e7ecbd96cdf50",
}
# Published in docs/modeling/scania_s5_s11.md for the original artifact.
RECORDED = {"vehicle_ap": 0.156864, "raw_ap": 0.175911, "vehicle_roc_auc": 0.845452,
            "vehicle_brier": 0.023230, "vehicle_log_loss": 0.096886}
RECORDED_CONFUSION = {"tn": 176935, "fp": 91, "fn": 4927, "tp": 110}
STATUSES = {"no_recorded_repair_within_48": 0, "recorded_repair_within_48": 1,
            "unknown_short_censored_followup": -1}
CAPACITY = 0.05
LANDMARK_SEED = 20261222


def _spans(path, parts):
    size = path.stat().st_size
    with path.open("rb") as stream:
        names = stream.readline().decode("utf-8-sig").strip().split(",")
        starts = [stream.tell()]
        for part in range(1, parts):
            stream.seek(size * part // parts)
            stream.readline()
            starts.append(stream.tell())
    return names, list(zip(starts, [*starts[1:], size], strict=True))


def _count(path, span):
    with path.open("rb") as stream:
        stream.seek(span[0])
        left, lines, last = span[1] - span[0], 0, b"\n"
        while left:
            block = stream.read(min(left, 1 << 24))
            left -= len(block)
            lines += block.count(b"\n")
            last = block[-1:]
    return lines + (last != b"\n")


class _Span(io.RawIOBase):
    def __init__(self, path, span):
        self.stream, self.left = path.open("rb"), span[1] - span[0]
        self.stream.seek(span[0])

    def readable(self):
        return True

    def readinto(self, buffer):
        block = self.stream.read(min(self.left, len(buffer)))
        buffer[:len(block)] = block
        self.left -= len(block)
        return len(block)


def _parse(path, span, names, first, target, keys):
    import pandas as pd

    x = np.lib.format.open_memmap(target, mode="r+")
    k = np.lib.format.open_memmap(keys, mode="r+")
    position = first
    reader = pd.read_csv(io.BufferedReader(_Span(path, span), 1 << 20), header=None, names=names,
                         dtype=dict.fromkeys(names[1:], "float64") | {names[0]: "int64"},
                         float_precision="round_trip", chunksize=25_000)
    for chunk in reader:
        stop = position + len(chunk)
        k[position:stop] = chunk.iloc[:, :2].to_numpy(dtype="float64")
        x[position:stop] = chunk.iloc[:, 2:].to_numpy(dtype="float64")
        position = stop
    x.flush()
    k.flush()
    return position


def ingest(source, work, parts=4):
    path = source / "train_operational_readouts.csv"
    names, spans = _spans(path, parts)
    if len(names) != SENSORS + 2 or names[:2] != ["vehicle_id", "time_step"]:
        raise ValueError("Unexpected operational readout schema.")
    np.lib.format.open_memmap(work / "x.npy", mode="w+", dtype="float64", shape=(ROWS, SENSORS)).flush()
    np.lib.format.open_memmap(work / "keys.npy", mode="w+", dtype="float64", shape=(ROWS, 2)).flush()
    with ProcessPoolExecutor(parts) as pool:
        counts = list(pool.map(_count, [path] * parts, spans))
        if sum(counts) != ROWS:
            raise ValueError("Unexpected number of source readouts.")
        firsts = np.cumsum([0, *counts[:-1]]).tolist()
        ends = list(pool.map(_parse, [path] * parts, spans, [names] * parts, firsts,
                             [work / "x.npy"] * parts, [work / "keys.npy"] * parts))
    if ends != np.cumsum(counts).tolist():
        raise ValueError("A source segment was not read completely.")
    return names[2:]


def align(keys):
    """Attach the existing split and outcome manifest to every source row."""
    holdout = np.empty(ROWS, dtype=bool)
    label = np.empty(ROWS, dtype="int8")
    with MANIFEST.open(encoding="utf-8-sig", newline="") as stream:
        for i, row in enumerate(csv.DictReader(stream)):
            if (float(row["vehicle_id"]) != keys[i, 0] or float(row["time_step"]) != keys[i, 1]
                    or int(row["original_csv_row"]) != i + 2):
                raise ValueError("The manifest and source rows are not aligned.")
            holdout[i] = row["internal_vehicle_partition"] == "internal_holdout"
            label[i] = STATUSES[row["horizon48_outcome_status"]]
    if i != ROWS - 1:
        raise ValueError("The manifest does not cover every readout.")
    same = np.r_[False, keys[1:, 0] == keys[:-1, 0]]
    if (~same).sum() != len(np.unique(keys[:, 0])) or np.any(keys[1:, 1][same[1:]] <= keys[:-1, 1][same[1:]]):
        raise ValueError("Vehicle histories must be contiguous and ordered.")
    return holdout, label, np.where(same, np.arange(ROWS) - 1, -1)


def scores(model, x, times, previous, rows, block=4096):
    return np.concatenate([model.predict_proba(temporal.summary(x, times, previous, rows[i:i + block]))[:, 1]
                           for i in range(0, len(rows), block)])


def holdout_metrics(vehicles, target, score):
    from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

    _, inverse, counts = np.unique(vehicles, return_inverse=True, return_counts=True)
    weight = 1 / counts[inverse]
    flagged = score >= 0.5
    return {
        "vehicle_ap": float(average_precision_score(target, score, sample_weight=weight)),
        "raw_ap": float(average_precision_score(target, score)),
        "vehicle_roc_auc": float(roc_auc_score(target, score, sample_weight=weight)),
        "vehicle_brier": float(brier_score_loss(target, score, sample_weight=weight)),
        "vehicle_log_loss": float(log_loss(target, score, sample_weight=weight)),
    }, {"tn": int((~flagged & (target == 0)).sum()), "fp": int((flagged & (target == 0)).sum()),
        "fn": int((~flagged & (target == 1)).sum()), "tp": int((flagged & (target == 1)).sum())}


def digest_order(seed, *parts):
    return hashlib.sha256("|".join(map(str, (seed, *parts))).encode()).hexdigest()


def wilson(successes, total):
    if not total:
        return None
    z, p = 1.959964, successes / total
    centre, spread = p + z * z / (2 * total), z * (p * (1 - p) / total + z * z / (4 * total * total)) ** 0.5
    return [round((centre + sign * spread) / (1 + z * z / total), 4) for sign in (-1, 1)]


def capacity_policy(vehicles, label, score):
    """Set a top-5% review cut on half the holdout vehicles, then measure it on the other half."""
    landmarks, position = {}, {}
    for i, vehicle in enumerate(vehicles.tolist()):
        position[vehicle] = position.get(vehicle, 0) + 1
        key = digest_order(LANDMARK_SEED, vehicle, position[vehicle])
        if vehicle not in landmarks or key < landmarks[vehicle][0]:
            landmarks[vehicle] = (key, i)
    policy_half = {v for v in landmarks if int(digest_order("policy-half", v), 16) % 2 == 0}
    chosen = np.array([i for v, (_, i) in landmarks.items() if v in policy_half])
    threshold = float(np.quantile(score[chosen], 1 - CAPACITY))
    rest = np.array([i for v, (_, i) in landmarks.items() if v not in policy_half])
    known = rest[label[rest] >= 0]
    flagged = score[known] >= threshold
    positive = label[known] == 1
    tp = int((flagged & positive).sum())
    return {
        "rule": "Review a vehicle when its score reaches the top 5% of one random readout per vehicle",
        "basis": "configs/scania_one_shot_acceptance_proposal_v1.json, exploratory capacity scenario",
        "approval": "ACADEMIC_PROPOSAL_NOT_OPERATIONALLY_APPROVED",
        "threshold": threshold, "labels_used_for_threshold": False,
        "threshold_vehicles": len(chosen), "evaluation_vehicles": len(rest),
        "evaluation": {
            "flagged_fraction_all": float((score[rest] >= threshold).mean()),
            "known_outcomes": len(known), "unknown_censored_outcomes": int(len(rest) - len(known)),
            "recorded_repairs": int(positive.sum()), "flagged_known": int(flagged.sum()),
            "true_positives": tp,
            "precision": tp / max(1, int(flagged.sum())), "precision_95ci": wilson(tp, int(flagged.sum())),
            "recall": tp / max(1, int(positive.sum())), "recall_95ci": wilson(tp, int(positive.sum())),
        },
    }, policy_half


def run(source=SOURCE, output=OUTPUT):
    from sklearn.ensemble import HistGradientBoostingClassifier

    paths = {name: MANIFEST if name == MANIFEST.name else source / name for name in PINS}
    for name, path in paths.items():
        if sha256_file(path) != PINS[name]:
            raise ValueError(f"Source fingerprint mismatch: {name}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    work = output / f"work_{stamp}"
    work.mkdir(parents=True)
    print("parsing", flush=True)
    sensors = ingest(source, work)
    x = np.load(work / "x.npy", mmap_mode="r")
    keys = np.load(work / "keys.npy")
    times = keys[:, 1]
    holdout, label, previous = align(keys)
    fit = np.flatnonzero(~holdout & (label >= 0))
    test = np.flatnonzero(holdout & (label >= 0))
    if (len(fit), len(test), int(label[fit].sum()), int(label[test].sum())) != (737995, 182063, 20721, 5037):
        raise ValueError("Cohort counts differ from the recorded protocol.")
    print("features", flush=True)
    matrix = np.lib.format.open_memmap(work / "features.npy", mode="w+", dtype="float64",
                                       shape=(len(fit), FEATURES))
    for i in range(0, len(fit), 4096):
        matrix[i:i + 4096] = temporal.summary(x, times, previous, fit[i:i + 4096])
    print("fitting", flush=True)
    model = HistGradientBoostingClassifier(max_iter=50, max_leaf_nodes=15, min_samples_leaf=50,
                                           early_stopping=False, random_state=42)
    model.fit(matrix, label[fit].astype(int))
    print("scoring", flush=True)
    measured, confusion = holdout_metrics(keys[test, 0], label[test], scores(model, x, times, previous, test))
    print(json.dumps({"measured": measured, "confusion": confusion}), flush=True)
    if (any(abs(measured[name] - value) > 1e-6 for name, value in RECORDED.items())
            or confusion != RECORDED_CONFUSION):
        raise ValueError(f"The rebuild does not reproduce the recorded metrics. Work kept in {work}")

    package = output / stamp
    package.mkdir()
    joblib.dump(model, package / "c1.joblib")
    held = np.flatnonzero(holdout)
    held_scores = scores(model, x, times, previous, held)
    policy, policy_half = capacity_policy(keys[held, 0].astype(int), label[held], held_scores)
    replay = held[[int(v) not in policy_half for v in keys[held, 0]]]
    np.save(package / "fleet_sensors.npy", x[replay])
    vehicles = keys[replay, 0].astype(int)
    np.savez(package / "fleet_index.npz", vehicle=vehicles, time_step=times[replay])
    wanted = set(vehicles.tolist())
    with paths["train_specifications.csv"].open(encoding="utf-8-sig", newline="") as stream:
        specs = {row.pop("vehicle_id"): row for row in csv.DictReader(stream)
                 if int(row["vehicle_id"]) in wanted}
    if len(specs) != len(wanted):
        raise ValueError("Specifications are missing for a replay vehicle.")
    (package / "fleet_specifications.json").write_text(json.dumps(specs), encoding="utf-8")
    report = {
        "schema": "scania-c1-package-v1", "run_id": stamp, "model": "scania-x-h48-boost",
        "status": "INTERNAL_RESEARCH_ONLY", "origin": "REBUILT_FROM_DOCUMENTED_RECIPE",
        "target": "First recorded Component X repair within 48 anonymized time steps",
        "horizon": 48, "unit": "anonymized time steps",
        "score_semantics": "RISK_SCORE_NOT_PROBABILITY",
        "sensors": sensors, "window": 4,
        "holdout": {"vehicles": 4680, "readouts": len(test), "metrics": measured,
                    "confusion_at_0_5": confusion, "recorded_reference": RECORDED},
        "policy": policy,
        "fleet": {"vehicles": len(wanted), "readouts": len(replay),
                  "scope": "Training-file vehicles held out of the C1 fit and of the policy threshold",
                  "outcomes_stored": False},
        "specifications_used_by_model": False,
        "source_sha256": PINS, "official_validation_opened": False, "official_test_opened": False,
        "runtime": {"python": sys.version.split()[0],
                    **{name: version(name) for name in ("numpy", "scikit-learn", "joblib")}},
        "files": {path.name: sha256_file(path) for path in sorted(package.iterdir())},
    }
    (package / "package.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    del x, matrix
    shutil.rmtree(work)
    print(json.dumps({"package": str(package), "package_sha256": sha256_file(package / "package.json"),
                      "policy": policy, "fleet": report["fleet"], "model_sha256": report["files"]["c1.joblib"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    run(parser.parse_args().source)
