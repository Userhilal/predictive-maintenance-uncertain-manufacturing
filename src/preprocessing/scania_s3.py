"""SCANIA S3. Run as a standalone script; the audit hook lasts for the process."""
import csv
import json
import os
import stat
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import prepare_scania as index
import audit_scania_cutoffs as cut
import audit_scania_horizon48 as horizon
import build_scania_training_manifest as manifest
import profile_scania_trainfit_sensors as stats
import review_scania_sensor_profile as quality
import create_scania_model_input_contract as contract

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw/scania"
AUDIT = DATA / "processed/scania_audit.json"
INV = DATA / "external/S1_2_20261215T134330439041Z/inventory.json"
PINS = {
    INV: "9bb0d028888b9f0426350bc72824d1c9937792c7dc2d2c158dd7614fbb9c200f",
    AUDIT: "b597798721d7e457855be4e927c131c6303cbed28de9fa8a825dac0c181aa512",
}
NAMES = ("train_operational_readouts.csv", "train_specifications.csv", "train_tte.csv",
         "validation_operational_readouts.csv", "validation_specifications.csv",
         "validation_labels.csv")
BOUNDS = (0, 6, 12, 24, 48)
EXPECTED = {"train_fit": (18869, 20721, 717274, 162292),
            "internal_holdout": (4681, 5037, 177026, 40102)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def source(name):
    if name not in NAMES:
        raise PermissionError("Outside SCANIA development scope")
    return RAW / name


def regular(p):
    # lstat each component before opening, including Windows junctions.
    if ".." in p.parts:
        raise PermissionError("Traversal")
    current = ROOT
    for part in p.relative_to(ROOT).parts:
        current /= part
        try:
            info = current.lstat()
        except FileNotFoundError:
            break
        if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024
                or (not stat.S_ISDIR(info.st_mode) and
                    (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1))):
            raise PermissionError("Indirect or non-regular path")


def guard(out):
    allowed = set(PINS) | {source(n) for n in NAMES}

    def check(event, args):
        if event != "open" or isinstance(args[0], int):
            return
        p = Path(os.fsdecode(args[0])).absolute()
        normalized = Path(os.path.abspath(p))
        if not (normalized.is_relative_to(DATA) or normalized.is_relative_to(ROOT / "reports")
                or normalized.suffix.lower() in {".csv", ".joblib", ".parquet", ".zip"}):
            return
        if not p.is_relative_to(out) and (p not in allowed or args[2] & (
                os.O_WRONLY | os.O_RDWR | os.O_TRUNC | os.O_CREAT | os.O_APPEND)):
            raise PermissionError("Unapproved source or write")
        regular(p)
    return check


def authenticate():
    for p, digest in PINS.items():
        regular(p)
        require(index.sha256_file(p) == digest, "Evidence hash mismatch")
    audit = index.validate_audit(AUDIT)  # reads only authenticated JSON metadata
    records = json.loads(INV.read_bytes())["scania"]["members"]
    hashes = {}
    for n in NAMES:
        p = source(n)
        regular(p)
        record, = [v for v in records if v["relative"] == n]
        hashes[n] = index.sha256_file(p)
        require(p.stat().st_size == record["size"] and
                hashes[n] == record["sha256"] == audit["checksums"][n]["sha256"], n)
    return audit, hashes


def save(path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(obj, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return path


def disjoint(a, b):
    require(a.isdisjoint(b), "Vehicle overlap")


def prepare(out, audit):
    details = {}
    schema = None
    ids = {}
    for split in ("train", "validation"):
        path = out / (split + "_observed_index.csv")
        raw = source(split + "_operational_readouts.csv")
        details[split], schema = index.index_observed_rows(
            raw, path, audit["splits"][split], schema)
        with path.open(newline="", encoding="utf-8") as f:
            ids[split] = {r["vehicle_id"] for r in csv.DictReader(f)}
        # Structural linkage only. Never interpret the official class.
        for suffix in ("specifications", "tte" if split == "train" else "labels"):
            with source(f"{split}_{suffix}.csv").open(encoding="utf-8-sig", newline="") as f:
                reader = csv.reader(f)
                col = next(reader).index("vehicle_id")
                keys = [r[col] for r in reader]
                require(len(keys) == len(ids[split]) and set(keys) == ids[split], "IDs")
    disjoint(ids["train"], ids["validation"])
    save(out / "preparation_report.json", dict(
        status="REAL_SCANIA_V2_OBSERVATION_INDEX_CREATED", source=index.SOURCE_URL,
        scope="S3 train and validation only", splits=details, vehicle_overlap=0,
        local_source_hashes_match_audit=True, publisher_hash_verification=False,
        no_synthetic_observations=True, no_new_sensor_measurements=True,
        no_imputation_or_row_synthesis=True, targets_not_copied_or_derived=True,
        source_csvs_unchanged=True, time_gap_uses_only_previous_observed_readout=True,
        not_a_model_training_dataset=True))
    return schema


def outcome(delay, event):
    require(delay.is_finite() and delay > 0 and event in (0, 1), "Invalid endpoint")
    if event and delay <= 48:
        return "1"
    return "0" if delay >= 48 else ""


def verify_rows(folder):
    endpoints = cut.load_original_endpoints(source("train_tte.csv"), 23550)
    groups = {k: set() for k in EXPECTED}
    counts = Counter()
    bounds = {str(ev): dict.fromkeys(BOUNDS, 0) for ev in (0, 1)}
    with (folder / "train_original_observation_manifest.csv").open(
            encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        require(next(reader) == list(manifest.FIELDS), "Manifest schema")
        for line, (vehicle, t, row, _, group, status, label) in enumerate(reader, 2):
            end, ev = endpoints[vehicle]
            delay = end - Decimal(t)
            expected = outcome(delay, ev)
            position = ("1", "0", "").index(expected)
            require(int(row) == line and status == manifest.STATUSES[position]
                    and label == expected and group == manifest.vehicle_partition(vehicle),
                    "Target or partition mismatch")
            if delay in BOUNDS:
                bounds[str(ev)][int(delay)] += 1
            groups[group].add(vehicle)
            counts[group, position] += 1
    disjoint(*groups.values())
    for g, reference in EXPECTED.items():
        require((len(groups[g]), *(counts[g, j] for j in range(3))) == reference, g)
    require(list(bounds["0"].values()) == [0, 752, 758, 823, 821] and
            list(bounds["1"].values()) == [0, 91, 87, 99, 108], "S2 boundaries")
    return bounds


def validate_schema(names, schema):
    require(names == schema and len(set(names)) == len(names) == 105
            and not set(names).intersection(contract.FORBIDDEN), "Predictor allowlist")


def main():
    if len(sys.argv) != 1:
        raise SystemExit("No arguments or input paths allowed")
    start = time.perf_counter()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = DATA / "processed/scania_s3_v1" / stamp
    regular(out)
    subprocess.run(["git", "check-ignore", "-q", "--", out.relative_to(ROOT).as_posix()],
                   cwd=ROOT, check=True)
    sys.addaudithook(guard(out))
    timings = {}
    def mark(stage):
        timings[stage] = round(time.perf_counter() - start, 3)
        print(stage, timings[stage], flush=True)

    audit, hashes = authenticate()
    out.mkdir(parents=True, exist_ok=False)
    print(out, flush=True)
    mark("sources")
    schema = prepare(out, audit)
    mark("indexes")
    save(out / "scania_cutoff_audit.json", cut.audit_real_cutoffs(AUDIT, RAW, out))
    h = save(out / "scania_horizon48_audit.json", horizon.inspect(AUDIT, RAW, out))
    mark("audits")
    folder = out / "training"
    report = manifest.build(AUDIT, h, RAW, out, folder)
    boundaries = verify_rows(folder)
    mark("manifest")
    p = save(out / "scania_trainfit_sensor_profile.json", stats.profile(AUDIT, RAW, folder))
    review = quality.review(p)
    r = save(out / "scania_sensor_quality_review.json", review)
    mark("profile")
    result = contract.build(folder / "manifest_report.json", p, r)
    validate_schema(result["source_sensor_column_names_in_original_order"], schema)
    result.update(value_type="finite numeric or missing", missing="blank CSV field, native missing",
                  availability="current operational row only", scope="S3 internal binary 48")
    save(out / "scania_model_input_contract.json", result)
    require(authenticate()[1] == hashes, "Source changes")
    mark("verified")
    save(out / "development_acceptance_report.json", dict(
        status="S3_INTERNAL_BINARY_48_VERIFIED", official="BLOCKED_TASK_TARGET_MISMATCH",
        validation="structural only", test="locked", historical_binary_identity="not established",
        vehicle_overlap=0, boundary_counts_by_event=boundaries,
        outcomes=report["readout_outcome_by_partition"], supervised_unknown=False,
        observed=review["observed_source_sensor_values_in_fit"],
        missing=review["original_missing_sensor_cells_in_fit"],
        extreme_flags=review["descriptive_extreme_distance_candidates_count"]))
    modules = [index, cut, horizon, manifest, stats, quality, contract]
    code = [Path(__file__).resolve(), *(Path(m.__file__).resolve() for m in modules)]
    files = [*out.iterdir(), *folder.iterdir()]
    outputs = {f.relative_to(out).as_posix(): dict(bytes=f.stat().st_size,
               sha256=index.sha256_file(f)) for f in files if f.is_file()}
    require(len(outputs) == 11, "Unexpected output inventory")
    recovery = save(out / "recovery_manifest.json", dict(
        version="scania-s3-v1", utc=stamp, python=sys.version, elapsed_seconds=timings,
        pins={k.relative_to(ROOT).as_posix(): v for k, v in PINS.items()}, sources=hashes,
        code={k.relative_to(ROOT).as_posix(): index.sha256_file(k) for k in code},
        outputs=outputs))
    print("SHA256", index.sha256_file(recovery), flush=True)


if __name__ == "__main__":
    main()
