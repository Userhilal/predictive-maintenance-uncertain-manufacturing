"""Fixed S3 inputs for observation-level development. No configurable data paths."""
import csv
import hashlib
import io
import json
import os
import sys
from contextlib import ExitStack
from dataclasses import dataclass
from decimal import Decimal
from itertools import zip_longest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src/preprocessing"))
try:
    import scania_s3 as s3
finally:
    sys.path.pop(0)

DATA = s3.DATA
RUN = DATA / "processed/scania_s3_v1/20261215T141631775847Z"
PIN = "f9d2f5e4a311d75fa68a1bfb2af020d294825be7a6a123bad2e98cfbb8fbd11d"
REC = RUN / "recovery_manifest.json"
CONTRACT = RUN / "scania_model_input_contract.json"
MANIFEST = RUN / "training/train_original_observation_manifest.csv"
INDEX = RUN / "train_observed_index.csv"
RAW = s3.source("train_operational_readouts.csv")
ALLOWED = (REC, CONTRACT, MANIFEST, INDEX, RAW)
FIT, HOLD = "train_fit", "internal_holdout"
require = s3.require


def guard(out):
    def check(event, args):
        if event != "open" or isinstance(args[0], int):
            return
        path = Path(os.fsdecode(args[0])).absolute()
        norm = Path(os.path.abspath(path))
        if norm.is_relative_to(s3.DATA) or norm.is_relative_to(ROOT / "reports") or (
                norm.suffix.lower() in {".csv", ".joblib", ".parquet", ".zip"}):
            if not path.is_relative_to(out) and (path not in ALLOWED or args[2] & (
                    os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)):
                raise PermissionError("S4 access denied")
            s3.regular(path)
    return check


def checked(stack, path, expected):
    if path not in ALLOWED:
        raise PermissionError("Outside S4 inputs")
    s3.regular(path)
    stream = stack.enter_context(path.open("rb"))
    digest = hashlib.file_digest(stream, "sha256").hexdigest()
    require(digest == expected, "Input mismatch: " + path.name)
    stream.seek(0)
    return stream


def references(stack):
    record = json.load(checked(stack, REC, PIN))
    digests = {p: record["outputs"][p.relative_to(RUN).as_posix()]["sha256"]
               for p in (CONTRACT, MANIFEST, INDEX)}
    digests[RAW] = record["sources"][RAW.name]
    require(digests[CONTRACT] == "e54d507684080cd524adba95e72bb9ffc3de208182caed308a809ebece216cde"
            and digests[MANIFEST] == "e4265f5f315b10d32f0176285ab920af4f8940f0bd6893e3e25e7ecbd96cdf50",
            "Unexpected S3 pins")
    for mod in (s3, s3.manifest, s3.index):
        path = Path(mod.__file__).resolve()
        require(s3.index.sha256_file(path) == record["code"][path.relative_to(ROOT).as_posix()],
                "Historical code changed")
    return digests


def aligned(raw, idx, targets, schema):
    header = next(raw)
    require(header[:2] == ["vehicle_id", "time_step"], "Source metadata")
    s3.validate_schema(header[2:], schema)
    require(next(idx) == list(s3.index.INDEX_COLUMNS) and
            next(targets) == list(s3.manifest.FIELDS), "S3 headers")
    prior = {}
    labels = dict(zip(s3.manifest.STATUSES, ("1", "0", "")))
    for line, (row, ix, target) in enumerate(zip_longest(raw, idx, targets), 2):
        require(row is not None and ix is not None and target is not None
                and len(row) == 107 and len(ix) == 8 and len(target) == 7, "Missing row")
        vehicle, stamp = row[:2]
        t = Decimal(stamp)
        last, ordinal, group = prior.get(vehicle, (None, 0, None))
        require(vehicle and t.is_finite() and t >= 0 and (last is None or t > last),
                "Duplicate or unordered observation")
        if group is None:
            group = s3.manifest.vehicle_partition(vehicle)
        key = [vehicle, stamp, str(line), str(ordinal + 1)]
        require(target[:4] == ix[:4] == key and target[4] == group, "Alignment")
        require(labels.get(target[5]) == target[6], "Target/status mismatch")
        prior[vehicle] = t, ordinal + 1, group
        values = [float(v) if v != "" else np.nan for v in row[2:]]
        # A textual NaN must never be interpreted as a blank.
        blank = row.count("")
        require(int(ix[7]) == blank and int(ix[6]) == 105 - blank, "Missingness")
        yield group, key, target[6], values, blank


def weights(vehicles):
    _, inverse, counts = np.unique(vehicles, return_inverse=True, return_counts=True)
    w = 1.0 / counts[inverse]
    totals = np.bincount(inverse, weights=w)
    error = float(np.max(np.abs(totals - 1)))
    require(error <= 1e-12, "Vehicle weight sum")
    return w, error


@dataclass
class Cohort:
    X: np.ndarray
    y: np.ndarray
    ids: list
    keys: list
    w: np.ndarray | None = None


def load():
    groups = {g: Cohort(np.empty((pos + neg, 105), dtype=np.float64),
                        np.empty(pos + neg, dtype=np.uint8), [], [])
              for g, (_, pos, neg, _) in s3.EXPECTED.items()}
    vehicles = {g: set() for g in groups}
    unknown = dict.fromkeys(groups, 0)
    missing = 0
    with ExitStack() as stack:
        digests = references(stack)
        streams = {p: checked(stack, p, h) for p, h in digests.items()}
        schema = json.load(streams[CONTRACT])["source_sensor_column_names_in_original_order"]
        readers = [csv.reader(stack.enter_context(io.TextIOWrapper(
            streams[p], encoding="utf-8-sig", newline=""))) for p in (RAW, INDEX, MANIFEST)]
        for g, key, label, values, blank in aligned(*readers, schema):
            missing += blank
            vehicles[g].add(key[0])
            if not label:
                check_values(np.asarray(values), blank)
                unknown[g] += 1
                continue
            a = groups[g]
            i = len(a.ids)
            a.X[i] = values
            check_values(a.X[i], blank)
            a.y[i] = int(label)
            a.ids.append(key[0])
            if g == HOLD:
                a.keys.append(key)
        for p, stream in streams.items():
            stream.seek(0)
            require(hashlib.file_digest(stream, "sha256").hexdigest() == digests[p],
                    "Changed while loading")
    s3.disjoint(*vehicles.values())
    require(missing == 354634, "Original missing cells")
    summary = {}
    for g, a in groups.items():
        n, pos, neg, unknown_n = s3.EXPECTED[g]
        require(len(vehicles[g]) == n and len(a.ids) == pos + neg and
                int(a.y.sum()) == pos and unknown[g] == unknown_n, "Count drift")
        a.w, error = weights(a.ids)
        eligible = len(set(a.ids))
        # One holdout vehicle has only 14 short-censored rows.
        require(eligible == (18869 if g == FIT else 4680), "S3 supervised vehicles")
        blanks = sum(int(np.isnan(a.X[i:i+8192]).sum()) for i in range(0, len(a.ids), 8192))
        if g == FIT:
            require(blanks == 226017, "Train-fit missing cells")
        summary[g] = dict(X_shape=a.X.shape, y_shape=a.y.shape, X_bytes=a.X.nbytes,
                          y_bytes=a.y.nbytes, weights_bytes=a.w.nbytes, missing=blanks,
                          eligible=eligible, vehicles=n, unknown=unknown[g], positive=pos,
                          negative=neg, max_weight_error=error, prevalence=float(a.y.mean()),
                          weighted_prevalence=float(np.average(a.y, weights=a.w)))
    return groups[FIT], groups[HOLD], summary, {p.name: h for p, h in digests.items()}


def check_values(array, blank):
    require(not np.isinf(array).any() and np.isnan(array).sum() == blank,
            "Nonfinite numerical field")
