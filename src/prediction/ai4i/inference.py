"""AI4I H1. Physical records only. No split or file input for prediction."""
import argparse
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
import math
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.ensemble import RandomForestClassifier

from .inference_kernels import decisions, diagnostics, positive_shap

VERSION = "ai4i-rf-sigmoid-v1.0.0"
STATUS = "FROZEN_ACADEMIC_INFERENCE_COMPONENT_TEST_PENDING"
FREEZE = "8bc4976f4a7daf32de30c560304e3d79571dd2982dc04d2de2ae831026b3dd46"
MODEL = "d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a"
FIELDS = ("air_temperature_K", "process_temperature_K", "rotational_speed_rpm",
          "torque_Nm", "tool_wear_min")
REQUIRED = {"product_type", *FIELDS}
CORE = ("numpy", "scipy", "pandas", "scikit-learn", "joblib", "threadpoolctl",
        "python-dateutil", "tzdata", "narwhals", "cloudpickle")
EXTRA = ("shap", "numba", "llvmlite", "slicer", "packaging",
         "tqdm", "typing-extensions", "colorama")


def checked(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or linked file: " + path.name)
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("SHA-256 mismatch: " + path.name)
    return data


def verify(directory, trusted):
    root = Path(directory)
    info = json.loads(checked(root/"integrity.json", trusted))
    files = info["files"]
    if (info["status"] != STATUS or info["candidate"] != VERSION
            or files.get(VERSION+".json") != FREEZE or files.get("candidate.joblib") != MODEL):
        raise ValueError("Invalid release")
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*")
              if p.is_file() and "__pycache__" not in p.relative_to(root).parts and p != root/"integrity.json"}
    if actual != set(files) or any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("Package inventory mismatch")
    return {name: checked(root/name, digest) for name, digest in files.items()}


def encode(records, spec):
    if not isinstance(records, (list, tuple)) or not records:
        raise ValueError("Expected nonempty batch")
    rows, warnings = [], []
    for i, row in enumerate(records):
        if (not isinstance(row, dict) or set(row)-{"udi"} != REQUIRED
                or type(row["product_type"]) is not str or row["product_type"] not in spec["one_hot"]
                or ("udi" in row and (type(row["udi"]) is not int or row["udi"] <= 0))):
            raise ValueError(f"Invalid fields, product type or UDI at row {i}")
        values = [int(row["product_type"] == t) for t in spec["one_hot"]]
        flags = []
        for field, key in zip(FIELDS, spec["physical_order"], strict=True):
            v = row[field]
            if (type(v) not in (int, float) or v < 0 or v > sys.float_info.max
                    or not math.isfinite(v) or (v == 0 and field != "tool_wear_min")):
                raise ValueError(f"Invalid {field} at row {i}")
            s = spec["numeric"][key]
            z = (v-s["train_only_mean"])/s["train_only_population_std"]
            if not math.isfinite(z) or abs(z) > float(np.finfo(np.float32).max):
                raise ValueError(f"Outside RF numeric domain at row {i}")
            values.append(z)
            if not s["train_only_min_observed"] <= v <= s["train_only_max_observed"]:
                flags.append(field)
        gap = row[FIELDS[1]]-row[FIELDS[0]]
        if not 7.6-1e-12 <= gap <= 12.1+1e-12:
            flags.append("thermal_gap_K")
        warnings.append(flags)
        rows.append(values)
    X = pd.DataFrame(rows, columns=spec["order"])
    if X.dtypes.astype(str).tolist() != spec["dtypes"]:
        raise ValueError("Feature types")
    return X, warnings


class Predictor:
    def __init__(self, directory, trusted_sha256):
        files = verify(directory, trusted_sha256)
        self._spec = s = json.loads(files[VERSION+".json"])
        if s["candidate_id"] != VERSION or s["model"]["sha256"] != MODEL:
            raise ValueError("Wrong frozen identity")
        self._versions = s["environment"]["installed"]
        self._check_versions(CORE)
        # Deserialize the authenticated bytes, never reopen a supplied path.
        b = joblib.load(BytesIO(files["candidate.joblib"]))
        rf = b["model"]
        if (type(rf) is not RandomForestClassifier or list(rf.classes_) != [0, 1]
                or len(rf.estimators_) != 200 or b["status"] != s["model"]["historical_status"]
                or list(rf.feature_names_in_) != s["inputs"]["order"]
                or list(b["features"]) != s["inputs"]["order"]
                or json.loads(json.dumps(b["sources"])) != s["sources"]
                or b["threshold"] != s["primary"]["threshold"]
                or json.loads(json.dumps(rf.get_params())) != s["model"]["params"]):
            raise ValueError("Invalid frozen bundle")
        self._model, self._explainer = rf, None

    def _check_versions(self, names):
        if sys.version_info[:3] != (3, 11, 9) or any(version(n) != self._versions[n] for n in names):
            raise RuntimeError("Use frozen Python and package versions")

    def _explain(self, X, raw, rows):
        config = self._spec["shap"]
        if self._explainer is None:
            self._check_versions(EXTRA)
            import shap
            self._explainer = shap.TreeExplainer(self._model, model_output=config["model_output"],
                                                 feature_perturbation=config["feature_perturbation"])
        phi, base, _ = positive_shap(self._model.classes_, self._explainer(X, check_additivity=True), raw)
        if abs(base-config["reference"]) > config["atol"]:
            raise ValueError("SHAP reference")
        results = []
        for i, vals in enumerate(phi):
            effect = dict(zip(X.columns, vals.tolist(), strict=True))
            ranked = sorted(effect, key=lambda k: -abs(effect[k]))
            results.append(dict(output="raw_rf_score", positive_class=1, reference=base,
                                contributions=effect, physical_values={k: rows[i][k] for k in sorted(REQUIRED)},
                                increasing=[k for k in ranked if effect[k] > 0][:3],
                                decreasing=[k for k in ranked if effect[k] < 0][:3],
                                additivity_error=abs(base+float(vals.sum())-float(raw[i]))))
        return results

    def predict(self, record, *, explain=False):
        return self.predict_batch([record], explain=explain)[0]

    def predict_batch(self, records, *, explain=False):
        if type(explain) is not bool:
            raise ValueError("Boolean explain required")
        s = self._spec
        X, flags = encode(records, s["inputs"])
        a = X.to_numpy()
        # n_jobs=1. Accumulate in estimator order, matching RF.predict_proba.
        trees = np.stack([tree.predict_proba(a)[:, 1] for tree in self._model.estimators_])
        raw = np.zeros(len(X))
        for scores in trees:
            raw += scores
        raw /= len(trees)
        p = expit(raw*s["sigmoid"]["coef"]+s["sigmoid"]["intercept"])
        binary, action = decisions(p)
        # Same reduction order for every batch width, including singletons.
        d = diagnostics(p, np.ascontiguousarray(trees.T).T)
        explanations = self._explain(X, raw, records) if explain else None
        result = []
        for i, row in enumerate(records):
            item = dict(source="AI4I", model_version=VERSION, status=STATUS,
                        target="Machine failure = 1", raw_rf_score=float(raw[i]),
                        calibrated_failure_probability=float(p[i]), binary_prediction=int(binary[i]),
                        decision_threshold=s["primary"]["threshold"],
                        normalized_entropy=float(d["entropy"][i]), tree_dispersion=float(d["dispersion"][i]),
                        distance_to_threshold=float(d["distance"][i]),
                        review_boundary=s["complementary"]["distance_max"],
                        selective_decision=str(action[i]), input_validation_status="VALID",
                        support_warnings=flags[i], technical_confirmation_recommended=bool(action[i]=="ALERT"))
            if "udi" in row:
                item["udi"] = row["udi"]
            if explain:
                item["explanation"] = explanations[i]
            result.append(item)
        return result


def main():
    cli = argparse.ArgumentParser(description=STATUS, allow_abbrev=False)
    cli.add_argument("--sha256", required=True, help="trusted integrity.json digest")
    cli.add_argument("--explain", action="store_true")
    cli.add_argument("product_type", choices=["H", "L", "M"])
    for key in FIELDS:
        cli.add_argument(key, type=float)
    args = cli.parse_args()
    try:
        model = Predictor(Path(__file__).resolve().parent.parent, args.sha256)
        result = model.predict({k: vars(args)[k] for k in REQUIRED}, explain=args.explain)
        print(json.dumps(result, allow_nan=False))
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        cli.error(str(exc))
