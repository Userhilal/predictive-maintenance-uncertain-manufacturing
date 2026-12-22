"""AI4I 2020 mode-level development data. Train and Validation memberships only.

The published CSV holds every partition in one file. Rows are kept only when their
UDI belongs to the pinned Stage 5 Train or Validation membership. The Stage 5 Test
membership file is never opened, and unmatched rows are dropped unread.
"""
import csv
from pathlib import Path

import numpy as np

from src.rag.ingest import sha256_file

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/ai4i2020.csv"
RAW_SHA256 = "dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e"
SPLITS = {
    "train": (6981, "60edbf92db41e72350e32556f6f9aa12abb938042a33f73e637241eccc78c0ae"),
    "validation": (1497, "2bdc69873d9f81e9cc88ccaf737204fae16a8c277c09c52eb3bda80fc06149b8"),
}
MODES = ("TWF", "HDF", "PWF", "OSF", "RNF")
MODE_NAMES = {
    "TWF": "Tool Wear Failure", "HDF": "Heat Dissipation Failure", "PWF": "Power Failure",
    "OSF": "Overstrain Failure", "RNF": "Random Failure",
}
FIELDS = ("air_temperature_K", "process_temperature_K", "rotational_speed_rpm",
          "torque_Nm", "tool_wear_min")
COLUMNS = ("Air temperature [K]", "Process temperature [K]", "Rotational speed [rpm]",
           "Torque [Nm]", "Tool wear [min]")
TYPES = ("L", "M", "H")
OSF_LIMIT = {"L": 11000.0, "M": 12000.0, "H": 13000.0}
RAW_FEATURES = ("type_L", "type_M", "type_H", *FIELDS)
PHYSICAL_FEATURES = (*RAW_FEATURES, "temperature_gap_K", "mechanical_power_W", "wear_torque_minNm")


def features(product_types, values, *, physical):
    """Encode raw readings, with optional derived physical quantities. No fitted state."""
    values = np.asarray(values, dtype=float)
    kinds = np.asarray(product_types)
    encoded = [(kinds == kind).astype(float) for kind in TYPES] + list(values.T)
    if physical:
        air, process, speed, torque, wear = values.T
        encoded += [process - air, torque * speed * 2 * np.pi / 60, wear * torque]
    return np.column_stack(encoded)


def published_rules(product_types, values):
    """Deterministic label definitions published with AI4I 2020 (HDF, PWF and OSF).

    TWF occurs at a random wear time between 200 and 240 min and RNF is a random
    draw, so neither has a deterministic rule.
    """
    air, process, speed, torque, wear = np.asarray(values, dtype=float).T
    power = torque * speed * 2 * np.pi / 60
    limits = np.array([OSF_LIMIT[kind] for kind in product_types])
    return {
        "HDF": (process - air < 8.6) & (speed < 1380),
        "PWF": (power < 3500) | (power > 9000),
        "OSF": wear * torque > limits,
    }


def load(raw=RAW, splits_dir=ROOT / "data/processed/stage5_eligible_splits"):
    if sha256_file(raw) != RAW_SHA256:
        raise ValueError("The AI4I CSV differs from the pinned published source.")
    membership = {}
    for split, (count, pin) in SPLITS.items():
        path = splits_dir / f"ai4i_{split}_eligible_udi_assignments.csv"
        if sha256_file(path) != pin:
            raise ValueError(f"The {split} membership differs from Stage 5.")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            ids = [row["UDI"] for row in csv.DictReader(stream)]
        if len(ids) != count or len(set(ids)) != count or membership.keys() & set(ids):
            raise ValueError("Stage 5 memberships overlap or changed size.")
        membership.update(dict.fromkeys(ids, split))
    rows = {split: [] for split in SPLITS}
    with raw.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            split = membership.get(row["UDI"])
            if split:
                rows[split].append(row)
    result = {}
    for split, records in rows.items():
        if len(records) != SPLITS[split][0]:
            raise ValueError("An eligible AI4I row is missing from the source.")
        result[split] = {
            "udi": np.array([int(row["UDI"]) for row in records]),
            "type": np.array([row["Type"] for row in records]),
            "values": np.array([[float(row[name]) for name in COLUMNS] for row in records]),
            "labels": np.array([[int(row[mode]) for mode in MODES] for row in records]),
        }
    return result
