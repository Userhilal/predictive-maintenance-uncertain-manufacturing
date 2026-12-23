"""Measure how far each model could go, without any training. Complements scripts/scientific_audit.py.

    .venv\\Scripts\\python -m scripts.scientific_limits --archive data/raw/industrial_fault_images.zip

It reads AI4I Train, Validation and quarantined rows, the Kaggle archive, and the stored SCANIA scores of
vehicles held out from the original training file. Protected Test files are never opened. Nothing is
fitted, recalibrated or saved except the JSON evidence.
"""
import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from scripts.scientific_audit import share
from src.artifacts import SOURCES
from src.manufacturing import ai4i_data
from src.rag.ingest import sha256_file
from src.registry import ROOT

OUTPUT = ROOT / "docs/modeling/scientific_limits.json"
QUARANTINE = ROOT / "data/processed/stage5_eligible_splits/ai4i_quarantined_27_source_udis.csv"
RUN = ROOT / "data/processed/scania_s5_v1/20261215T163803566426Z"
STORED = {RUN / "meta.npy": "cbe33ec18ad82fd406f3c7155a6a6434ee30411f5217f0b791ea10ee7b7b6d7d",
          RUN / "training/Boost.npy": "9d6e6f13240cd8f80109c1d32ebe2d95ec5b05699557b448480ae9a18fcce634"}
SPECIFICATIONS = "data/raw/scania/train_specifications.csv", "47cc9a67aee19d5e2ee8620fe8e467490b2125bacc7787ce781ce9f3c1f0c38f"
FIRST_HELD_OUT_ROW = 737995
AGENCIES = (b"shutterstock", b"istock", b"getty", b"adobe stock", b"adobestock", b"alamy", b"dreamstime", b"123rf", b"depositphotos")


def average_precision(target, score, weight=None):
    """Area under the precision-recall steps. Tied scores form one step."""
    weight = np.ones(len(score)) if weight is None else weight
    order = np.argsort(-score, kind="stable")
    target, score, weight = target[order], score[order], weight[order]
    last = np.append(np.flatnonzero(np.diff(score)), len(score) - 1)
    hits, seen = np.cumsum(weight * target)[last], np.cumsum(weight)[last]
    return float(np.sum(np.diff(hits, prepend=0) * hits / np.maximum(seen, 1e-300)) / hits[-1]) if hits[-1] else float("nan")


def ranking(target, score, weight=None):
    """ROC-AUC: chance that a positive ranks above a negative. A tie counts one half."""
    weight = np.ones(len(score)) if weight is None else weight
    order = np.argsort(score, kind="stable")
    target, score, weight = target[order], score[order], weight[order]
    start = np.insert(np.flatnonzero(np.diff(score)) + 1, 0, 0)
    good, bad = np.add.reduceat(weight * target, start), np.add.reduceat(weight * (1 - target), start)
    if not good.sum() or not bad.sum():
        return float("nan")
    return float(np.sum(good * (np.cumsum(bad) - bad / 2)) / good.sum() / bad.sum())


def interval(values):
    return [round(float(edge), 4) for edge in np.nanpercentile(values, [2.5, 97.5])]


def tool_wear():
    """TWF happens only when a tool is changed, and the dataset authors draw the outcome at random."""
    blocks = ai4i_data.load()
    joined = {key: np.concatenate([block[key] for block in blocks.values()]) for key in ("udi", "type", "values", "labels")}
    order = np.argsort(joined["udi"])
    udi, wear, failed = joined["udi"][order], joined["values"][order, 4], joined["labels"][order, 0] == 1
    follows = np.diff(udi) == 1  # The next row is visible, so the reset of the wear counter is certain.
    ends = np.flatnonzero(follows & (np.diff(wear) < 0))
    inside = np.flatnonzero(follows & (np.diff(wear) >= 0))
    # Published mechanism: change at a random wear between 200 and 240 minutes, 51 failures in 120 changes,
    # and 5, 3 or 2 minutes of wear per part for qualities H, M and L. The oracle knows every rule.
    rng, chance, step = np.random.default_rng(42), 51 / 120, {"L": 2, "M": 3, "H": 5}
    kinds = rng.choice([step["L"], step["M"], step["H"]], size=2_000_000, p=[.6, .3, .1])
    known, label, now, before, limit = np.zeros(len(kinds)), np.zeros(len(kinds)), 0, 0, rng.uniform(200, 240)
    for i, add in enumerate(kinds):
        if now > 200:
            low = max(before, 200)
            known[i] = chance * (min(now, 240) - low) / (240 - low)
        if now >= limit:
            label[i], now, before, limit = rng.random() < chance, 0, 0, rng.uniform(200, 240)
        else:
            before, now = now, now + add
    size, samples = len(blocks["validation"]["udi"]), []
    for start in range(0, len(kinds) - size, size):
        part = slice(start, start + size)
        if label[part].any():
            samples.append(average_precision(label[part], known[part]))
    cuts = np.unique(known[known > 0])
    cuts = cuts[:: max(1, len(cuts) // 400)]
    best = max(2 * label[known >= cut].sum() / ((known >= cut).sum() + label.sum()) for cut in cuts)
    return {"visible_tool_changes": len(ends), "wear_at_change": {"minimum": float(wear[ends].min()), "median": float(np.median(wear[ends])), "maximum": float(wear[ends].max())},
            "changes_with_failure": share(failed[ends].sum(), len(ends)), "failures_before_the_last_row_of_a_tool": share(failed[inside].sum(), len(inside)),
            "published_mechanism": {"failure_share_of_changes": chance, "simulated_rows": len(kinds), "seed": 42, "kind": "SIMULATED"},
            "oracle_average_precision": round(average_precision(label, known), 3), "oracle_best_f1": round(float(best), 3),
            "oracle_average_precision_on_a_validation_sized_sample_95": interval(samples),
            "reading": "The oracle knows the wear, the previous wear and the exact rule. Under the published rule, no model that reads one row can do better on average."}


def random_failure():
    """RNF: one usable case, because 18 of the 19 published cases contradict the general failure flag."""
    with QUARANTINE.open(encoding="utf-8-sig", newline="") as stream:
        held = {row["UDI"] for row in csv.DictReader(stream)}
    blocks = ai4i_data.load()
    if sha256_file(ai4i_data.RAW) != ai4i_data.RAW_SHA256:
        raise ValueError("The AI4I CSV differs from the pinned published source.")
    rows, flags = [], Counter()
    with ai4i_data.RAW.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["UDI"] in held:  # Quarantined rows belong to no partition.
                flags[f"machine_failure={row['Machine failure']}, RNF={row['RNF']}"] += 1
                if row["RNF"] == "1":
                    rows.append([float(row[name]) for name in ai4i_data.COLUMNS])
    train = blocks["train"]
    positive = train["labels"][:, 4] == 1
    cases, others = np.vstack([rows, train["values"][positive]]), train["values"][~positive]
    pool, scale = np.vstack([cases, others]), others.std(axis=0)
    gap = (cases.mean(axis=0) - others.mean(axis=0)) / scale
    rng, reached = np.random.default_rng(42), 0
    for _ in range(5000):
        chosen = rng.choice(len(pool), len(cases), replace=False)
        rest = (pool.sum(axis=0) - pool[chosen].sum(axis=0)) / (len(pool) - len(cases))
        reached += np.max(np.abs((pool[chosen].mean(axis=0) - rest) / scale)) >= np.max(np.abs(gap))
    return {"quarantined_rows_by_flags": dict(sorted(flags.items())), "usable_positives": {name: int(block["labels"][:, 4].sum()) for name, block in blocks.items()},
            "published_chance_per_row": .001, "expected_average_precision_of_a_perfect_model": .001,
            "rows_needed_for_30_positives": 30000,
            "cases_compared_with_train": len(cases), "largest_standardized_gap": round(float(np.max(np.abs(gap))), 2),
            "standardized_gaps": dict(zip(ai4i_data.FIELDS, np.round(gap, 2).tolist(), strict=True)), "permutation_p_value_of_the_largest_gap": round((reached + 1) / 5001, 3),
            "reading": "The cause is drawn independently of the readings. More data would not create a signal."}


def pictures(archive):
    """What the files themselves say about their origin, and how many pictures a firm answer needs."""
    found, agencies, metadata, numbered, total = Counter(), 0, 0, 0, 0
    with ZipFile(archive) as source:
        for info in source.infolist():
            name = Path(info.filename)
            if info.is_dir() or name.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif", ".bmp"):
                continue
            data = source.read(info)
            total += 1
            numbered += name.stem.strip("_ ").isdigit()
            low = data.lower()
            marks = {key for key, words in {"copyright": (b"copyright", b"<dc:rights"), "author": (b"<dc:creator", b"photoshop:credit"),
                                            "editing_software": (b"adobe photoshop",)}.items() if any(word in low for word in words)}
            found.update(marks)
            agencies += any(word in low for word in AGENCIES)
            metadata += bool(marks)
    recorded = json.loads((ROOT / "docs/modeling/vision_validation.json").read_text(encoding="utf-8"))["procedure"]
    accuracy = recorded["accuracy"]
    return {"files": total, "file_name_is_only_a_number": numbered, "files_with_origin_metadata": metadata, "metadata_kinds": dict(sorted(found.items())),
            "files_naming_a_picture_agency_in_their_metadata": agencies,
            "recall_interval_by_class": {name: row["95ci"] for name, row in recorded["recall_by_class"].items()},
            "accuracy_interval_width": round(accuracy["95ci"][1] - accuracy["95ci"][0], 3),
            "pictures_per_class_for_a_margin_of": {"10 points": 97, "5 points": 385},
            "rule": "1.96² × 0.25 / margin², the worst case of a proportion",
            "reading": "A missing mark proves nothing about rights. A present mark shows that the CC0 label does not cover every file."}


def fleet():
    """Stored scores of the original C1 ranking model on held-out training vehicles."""
    for path, digest in STORED.items():
        if sha256_file(path) != digest:
            raise ValueError(f"{path.name} differs from the recorded run.")
    vehicle, step, _, target, _ = np.load(RUN / "meta.npy")[FIRST_HELD_OUT_ROW:].T
    score = np.load(RUN / "training/Boost.npy")
    names, inverse, counts = np.unique(vehicle, return_inverse=True, return_counts=True)
    weight = 1 / counts[inverse]  # Each vehicle counts once.
    rng, draws = np.random.default_rng(42), 200
    copies = [np.bincount(rng.integers(0, len(names), len(names)), minlength=len(names))[inverse] * weight for _ in range(draws)]

    def measured(keep, spread=True):
        rows = {"vehicles": int(len(np.unique(vehicle[keep]))), "vehicles_with_a_repair_within_48_steps": int(len(np.unique(vehicle[keep & (target == 1)]))),
                "roc_auc": round(ranking(target[keep], score[keep], weight[keep]), 3)}
        return rows | ({"roc_auc_95": interval([ranking(target[keep], score[keep], copy[keep]) for copy in copies])} if spread else {})
    everything = np.ones(len(score), bool)
    limits = np.quantile(score, np.linspace(0, 1, 11))
    group = np.clip(np.searchsorted(limits, score, side="right") - 1, 0, 9)
    reliability = []
    for index in range(10):
        keep = group == index
        observed = [np.average(target[keep], weights=copy[keep]) for copy in copies]
        reliability.append({"tenth": index + 1, "mean_score": round(float(np.average(score[keep], weights=weight[keep])), 4),
                            "observed_share": round(float(np.average(target[keep], weights=weight[keep])), 4), "observed_95": interval(observed)})
    edges = np.quantile(step, [0, 1 / 3, 2 / 3, 1])
    ages = [{"steps_from": round(float(low), 1), "steps_to": round(float(high), 1)} | measured((step >= low) & (step <= high))
            for low, high in zip(edges, edges[1:], strict=False)]
    path, digest = SPECIFICATIONS
    if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
        raise ValueError("The SCANIA training specifications differ from the pinned file.")
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as stream:
        kinds = {int(row["vehicle_id"]): row["Spec_0"] for row in csv.DictReader(stream)}
    owned = np.array([kinds[int(name)] for name in names])[inverse]
    specifications = {name: measured(owned == name) for name in sorted(set(owned)) if len(np.unique(vehicle[(owned == name) & (target == 1)])) >= 30}
    # First alert of each repaired vehicle, for a threshold that flags 5 % of the vehicle-weighted readouts.
    order = np.argsort(-score)
    cut = score[order][np.searchsorted(np.cumsum(weight[order]) / weight.sum(), .05)]
    alert, repaired = score >= cut, np.unique(vehicle[target == 1])
    path, digest = SOURCES["SCANIA training repairs"]
    data = (ROOT / path).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("The SCANIA training outcomes differ from the pinned file.")
    end = {int(row["vehicle_id"]): float(row["length_of_study_time_step"]) for row in csv.DictReader(data.decode("utf-8-sig").splitlines())}
    lead, early = [], 0
    for name in repaired:
        own = (vehicle == name) & alert
        useful = own & (target == 1)
        lead.append(end[int(name)] - step[useful].min() if useful.any() else np.nan)
        early += (own & (target == 0)).any()
    lead, healthy = np.array(lead), np.setdiff1d(names, repaired)
    flagged = np.isin(healthy, np.unique(vehicle[alert]))
    return {"source": "Stored scores of the original C1 candidate. The installed package has the same metrics on the same vehicles", "vehicles": len(names), "bootstrap_draws": draws,
            "average_precision": round(average_precision(target, score, weight), 4), "all": measured(everything), "by_age_third": ages,
            "by_first_specification_with_30_repairs": specifications, "score_against_observed_share": reliability,
            "alert_on_5_percent_of_readouts": {
                "repaired_vehicles_flagged_in_their_last_48_steps": share(np.isfinite(lead).sum(), len(lead)),
                "steps_between_first_useful_alert_and_repair": {str(q): round(float(np.nanpercentile(lead, q)), 1) for q in (25, 50, 75)},
                "repaired_vehicles_also_flagged_earlier": share(early, len(lead)),
                "vehicles_without_a_known_repair_but_flagged_once": share(flagged.sum(), len(healthy))},
            "reading": "Follow-up ends for most vehicles, so a flagged vehicle without a repair is not proven to be a false alarm. Readouts with an unknown "
                       "outcome are left out, which raises the observed shares. Steps are anonymous units."}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    report = {"schema": "scientific-limits-v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "models_trained": 0,
              "recalibrations": 0, "protected_test_opened": False, "command": "python -m scripts.scientific_limits --archive <archive.zip>",
              "tool_wear_failure": tool_wear(), "random_failure": random_failure(), "pictures": pictures(args.archive), "scania": fleet()}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
