"""Why the tool wear failure (TWF) is badly predicted. No training, no threshold change, and the Test partition is never opened.

    python -m scripts.audit_ai4i_wear_failure
"""
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from src import registry
from src.manufacturing import ai4i_data as data
from src.manufacturing.predict import ModePredictor

OUTPUT = Path(__file__).resolve().parents[1] / "docs/modeling/ai4i_twf_audit.json"
WEAR = data.FIELDS.index("tool_wear_min")


def measure(part, model, name):
    values, labels = part["values"], part["labels"][:, data.MODES.index("TWF")].astype(bool)
    wear = values[:, WEAR]
    low, high = float(wear[labels].min()), float(wear[labels].max())
    inside = (wear >= low) & (wear <= high)
    others = [i for i in range(len(data.FIELDS)) if i != WEAR]
    # Inside the zone where it happens, does any other reading separate the failed machines from the others?
    separation = {data.FIELDS[i]: round(float(roc_auc_score(labels[inside], values[inside, i])), 3) for i in others}
    result = {"rows": len(wear), "failures": int(labels.sum()), "wear_of_failures_min": [low, high], "rows_in_that_wear_range": int(inside.sum()),
              "failure_share_in_that_range": round(float(labels[inside].mean()), 4),
              "roc_auc_of_the_other_readings_in_that_range": separation,
              "average_precision_of_wear_alone": round(float(average_precision_score(labels, wear)), 4)}
    if name == "validation":  # The served model learned the Training rows, so its score there would be flattering.
        score = model._scores(part["type"], values)["TWF"].mean(axis=0)
        flagged = score >= model.package["thresholds"]["TWF"]
        result["served_model"] = {"average_precision": round(float(average_precision_score(labels, score)), 4), "roc_auc": round(float(roc_auc_score(labels, score)), 4),
                                  "threshold": model.package["thresholds"]["TWF"], "alerts": int(flagged.sum()), "right": int((flagged & labels).sum()),
                                  "alerts_in_that_wear_range": int((flagged & inside).sum())}
    return result


if __name__ == "__main__":
    parts, model = data.load(), ModePredictor(*registry.entry("ai4i_modes"))
    report = {"schema": "ai4i-twf-audit-v1", "served_package_sha256": model.sha256, "test_opened": False,
              **{name: measure(parts[name], model, name) for name in ("train", "validation")},
              "reading": "TWF happens only at high wear, and there the other readings do not tell a failed tool from a working one. A rule that flags "
                         "the whole range is right about as often as the share of failures in it. Another threshold only trades recall for precision."}
    OUTPUT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=1))
