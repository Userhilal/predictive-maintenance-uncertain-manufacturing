"""Follow-up of the recorded diagnoses: quality of the readings, drift from the training data, and scores.

Everything is computed from the diagnoses saved on this computer. Below `ENOUGH` different complete records, no drift is given: a
few demonstrations would only look like one. The quality of the model itself needs confirmed failures, and none is recorded here.
"""
import json
import math
from pathlib import Path

from src.manufacturing import ai4i_data as data
from src.manufacturing.predict import LABELS

REFERENCE = Path(__file__).resolve().parents[1] / "configs/manufacturing_training_reference.json"
ENOUGH = 100
STABLE, SHIFTED = .10, .25  # Usual reading of the index, not a rule validated by an operator.
FLOOR = 1e-4  # An empty tenth would make the index infinite.


def stability(expected, counts):
    """Population stability index between the training shares and the counts of the recorded values."""
    total = sum(counts)
    pairs = [(max(share, FLOOR), max(count / total, FLOOR)) for share, count in zip(expected, counts, strict=True)]
    return sum((seen - share) * math.log(seen / share) for share, seen in pairs)


def _tenths(edges, values):
    counts = [0] * (len(edges) + 1)
    for value in values:
        counts[sum(value >= edge for edge in edges)] += 1
    return counts


def _complete(row):
    return all(row["record"].get(field) is not None for field in ("product_type", *data.FIELDS))


def summary(rows, package_sha256=None, path=REFERENCE):
    """`rows` are saved diagnoses, each with its `record` and its `prediction`."""
    reference = json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else None
    if reference and package_sha256 and reference["served_package_sha256"] != package_sha256:
        reference = None  # Written for another model: comparing with it would mean nothing.
    distinct = list({json.dumps(row["record"], sort_keys=True): row for row in rows}.values())
    complete = [row for row in distinct if _complete(row)]
    current = [row for row in rows if package_sha256 is None or row["prediction"].get("package_sha256") == package_sha256]
    score_rows = {json.dumps(row["record"], sort_keys=True): row for row in current if _complete(row)}
    scores = {}
    for row in score_rows.values():
        for mode in row["prediction"]["modes"]:
            if mode["score"] is not None and mode["status"] != "ABSTAINED":
                bins = scores.setdefault(mode["mode"], {"counts": [0] * 10, "threshold": mode["threshold"]})
                bins["counts"][min(int(mode["score"] * 10), 9)] += 1
    quality = {
        "diagnoses": len(rows), "distinct": len(distinct), "repeated": len(rows) - len(distinct), "complete": len(complete),
        "outside_domain": sum(row["prediction"]["status"] == "OUT_OF_DISTRIBUTION" for row in distinct),
        "missing": {LABELS[field]: sum(row["record"].get(field) is None for row in distinct) for field in ("product_type", *data.FIELDS)}}
    drift = {"needed": ENOUGH, "available": len(complete), "fields": [], "limits": [STABLE, SHIFTED]}
    if reference is None:
        drift["status"] = "NO_REFERENCE"
    elif len(complete) < ENOUGH:
        drift["status"] = "NOT_ENOUGH_DATA"
    else:
        drift["status"] = "COMPUTED"
        for field in data.FIELDS:
            known = reference["fields"][field]
            index = stability(known["share"], _tenths(known["edges"], [row["record"][field] for row in complete]))
            drift["fields"].append({"name": LABELS[field], "index": round(index, 3),
                                    "level": "STABLE" if index < STABLE else "MODERATE" if index < SHIFTED else "SHIFTED"})
    return {"quality": quality, "drift": drift, "scores": scores,
            "score_scope": {"package_sha256": package_sha256, "excluded_diagnoses": len(rows) - len(current)},
            "performance": {"status": "NO_CONFIRMED_FAILURE"}}
