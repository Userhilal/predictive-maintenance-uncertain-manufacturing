"""Describe the served AI4I model without training anything: global importance, and the reference of the drift monitoring.

    python -m scripts.describe_ai4i_model

Importance: loss of average precision on the Validation rows when one reading is shuffled, 20 times with a fixed seed. The Test
partition is never opened. Reference: the tenths of each reading on the Training rows, as aggregated counts only.
"""
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score

from src import registry
from src.manufacturing import ai4i_data as data
from src.manufacturing.predict import LABELS, ModePredictor
from src.monitoring import REFERENCE

ROOT = Path(__file__).resolve().parents[1]
IMPORTANCE = ROOT / "docs/modeling/ai4i_importance.json"
REPEATS, SEED = 20, 20261223


def write(path, content):
    path.write_text(json.dumps(content, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def importance(model, held):
    kinds, values, rng = held["type"], held["values"], np.random.default_rng(SEED)

    def precision(rows):
        scores = {mode: members.mean(axis=0) for mode, members in model._scores(kinds, rows).items()}
        return {mode: average_precision_score(held["labels"][:, data.MODES.index(mode)], score) for mode, score in scores.items()}
    base = precision(values)
    drops = {mode: {} for mode in base}
    for i, field in enumerate(data.FIELDS):
        measured = {mode: [] for mode in base}
        for _ in range(REPEATS):
            rows = values.copy()
            rows[:, i] = rng.permutation(rows[:, i])
            for mode, value in precision(rows).items():
                measured[mode].append(base[mode] - value)
        for mode, losses in measured.items():
            drops[mode][field] = {"label": LABELS[field], "mean": round(float(np.mean(losses)), 4), "sd": round(float(np.std(losses, ddof=1)), 4)}
    return {mode: {"positives": int(held["labels"][:, data.MODES.index(mode)].sum()), "average_precision": round(float(base[mode]), 4),
                   "loss": drops[mode]} for mode in base}


def reference(train):
    fields = {}
    for i, field in enumerate(data.FIELDS):
        column = train["values"][:, i]
        edges = np.unique(np.quantile(column, np.linspace(0, 1, 11)))[1:-1]
        counts = np.bincount(np.searchsorted(edges, column, side="right"), minlength=len(edges) + 1)
        fields[field] = {"edges": [round(float(edge), 6) for edge in edges], "share": [round(float(count / len(column)), 6) for count in counts]}
    return fields


if __name__ == "__main__":
    parts, model = data.load(), ModePredictor(*registry.entry("ai4i_modes"))
    write(IMPORTANCE, {
        "schema": "ai4i-importance-v1", "served_package_sha256": model.sha256, "partition": "validation", "rows": len(parts["validation"]["udi"]),
        "method": f"Permutation importance, {REPEATS} repetitions, seed {SEED}. Loss of average precision.",
        "limit": "Correlated readings share their importance: speed and torque move together in this simulated dataset.",
        "modes": importance(model, parts["validation"])})
    write(REFERENCE, {"schema": "ai4i-training-reference-v1", "served_package_sha256": model.sha256, "partition": "training",
                      "rows": len(parts["train"]["udi"]), "fields": reference(parts["train"])})
    print(json.dumps(json.loads(IMPORTANCE.read_text(encoding="utf-8"))["modes"], ensure_ascii=False))
