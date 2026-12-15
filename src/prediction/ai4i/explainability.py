"""AI4I C/D. Pinned candidate and Validation-only model explanations."""
import hashlib
import json
import subprocess
import tomllib

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.metrics import average_precision_score

from . import candidate_model as cm
from .calibrate_random_forest import positive_scores
from .feature_contract import FEATURE_COLUMNS, PROJECT_ROOT, sha256_file

B = cm.OUTPUT_ROOT / "task_b_20261215T031028510736Z"
MODEL = "d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a"
MANIFEST = "46dd06c28f4ea3c59c4d5ea74c7ae25ae97811ccc0592c43e066b5885c14eb02"
META = (PROJECT_ROOT / "data/processed/ai4i_kaggle_multimodal_canonical"
        / "corrected_review_v1/eligible_ai4i/validation.csv")
META_HASH = "1a4f9febc8cc703c8c30e0e9caf80d5ecff0ebfc9ceed2461344220044192e0d"
FLAGS = ["TWF", "HDF", "PWF", "OSF", "RNF"]
NAMES = ["H", "L", "M", "Air", "Process", "Speed", "Torque", "Wear"]
GROUPS = ["Type"] + NAMES[3:]
PHYSICAL = ["Air temperature [K]", "Process temperature [K]", "Rotational speed [rpm]",
            "Torque [Nm]", "Tool wear [min]"]
REPEATS, SEED, TOL = 30, 42, 1e-8


def check_inputs():
    if sha256_file(B / "provenance.json") != MANIFEST or sha256_file(META) != META_HASH:
        raise ValueError("Manifest or metadata fingerprint")
    m = json.loads((B / "provenance.json").read_bytes())
    if m["candidate_sha256"] != MODEL or sha256_file(B / "candidate.joblib") != MODEL:
        raise ValueError("Untrusted model")
    for name, digest in m["output_sha256"].items():
        if sha256_file(B / name) != digest:
            raise ValueError("Task B output changed")
    for name, digest in m["code_sha256"].items():
        if name in ("uv.lock", "pyproject.toml"):
            blob = subprocess.check_output(["git", "show", m["git_head"] + ":" + name],
                                           cwd=PROJECT_ROOT)
            if digest not in {hashlib.sha256(b).hexdigest() for b in
                              (blob, blob.replace(b"\n", b"\r\n"))}:
                raise ValueError("Historical environment fingerprint")
            if name == "uv.lock":
                def packages(data):
                    return {(p["name"], p["version"]) for p in tomllib.loads(data.decode())["package"]}
                if packages(blob) - packages((PROJECT_ROOT / name).read_bytes()):
                    raise ValueError("Previous package versions changed")
        elif sha256_file(PROJECT_ROOT / name) != digest:
            raise ValueError("Task B source changed " + name)
    return m


def inputs():
    m = check_inputs()
    bundle, v, raw, p, trees, delta = cm.reconstruct(True, reuse=(B, MODEL))
    if bundle["sources"] != m["sources"] or v.split != "validation":
        raise ValueError("Candidate provenance")
    scores = cm.aligned(pd.read_csv(B / "validation_uncertainty_scores.csv",
                                    converters={"raw": float, "sigmoid": float}), v)
    delta.update(raw_b=cm.compare(raw, scores.raw), sigmoid_b=cm.compare(p, scores.sigmoid))
    meta = cm.aligned(pd.read_csv(META).rename(columns={"UDI": "source_udi",
                                                        "Machine failure": "actual_failure"}), v)
    if (not meta.original_stage5_split.eq("validation").all()
            or not meta[FLAGS].isin([0, 1]).all().all()
            or not np.array_equal(meta[FLAGS].max(axis=1), v.y)
            or not np.array_equal(meta.Type, np.array(NAMES[:3])[v.X.iloc[:, :3].values.argmax(1)])):
        raise ValueError("Metadata alignment")
    for key in PHYSICAL:
        spec = m["contract"]["numeric_fitted_original_train_only"][key]
        z = (meta[key] - spec["train_only_mean"]) / spec["train_only_population_std"]
        if not np.allclose(z, v.X[spec["derived_feature_name"]], atol=1e-10, rtol=0):
            raise ValueError("Physical units mismatch " + key)
    cases = scores.join(meta[["Type", *PHYSICAL, *FLAGS]])
    cases["tree_fraction_ge_half"] = (trees >= .5).mean(axis=0)
    cases["alert"] = p >= cm.THRESHOLD
    cases["pending_10"] = cases.rank_distance <= 149
    return bundle, v.X, cases, delta


def select(cases):
    tags = {}

    def add(ids, tag):
        for i in ids:
            tags.setdefault(i, []).append(tag)

    ordered = cases.sort_index()
    for cell in ("fn", "fp", "tp", "tn"):
        part = ordered[ordered.cell == cell].sort_values(
            "sigmoid", ascending=cell != "fp", kind="stable")
        ids = part.index
        if cell in ("tp", "tn"):
            ids = ids[[(len(ids)-1)*q//10 for q in (1, 3, 5, 7, 9)]]
        add(ids[:5] if cell == "fp" else ids, cell)
    add(ordered.sort_values("dispersion", ascending=False, kind="stable").index[:5], "high_sd")
    return tags


def shuffle(X, columns, order):
    result = X.copy()
    result.iloc[:, columns] = X.iloc[order, columns].to_numpy()
    return result


def permutations(bundle, X, cases):
    y = cases.actual_failure.to_numpy()
    base_ap = average_precision_score(y, cases.raw)
    base_bs = np.mean((y-cases.sigmoid.to_numpy())**2)
    s = bundle["sources"]["sigmoid"]
    records = []
    for i, group in enumerate(GROUPS):
        rng = np.random.default_rng(SEED)
        for repeat in range(REPEATS):
            order = rng.permutation(len(X))
            modified = shuffle(X, [0, 1, 2] if not i else [i+2], order)
            raw = positive_scores(bundle["model"], modified)
            p = expit(raw*s["coef"] + s["intercept"])
            records.append((group, repeat+1, base_ap-average_precision_score(y, raw),
                            np.mean((y-p)**2)-base_bs))
    frame = pd.DataFrame(records, columns=["group", "repeat", "ap_drop", "brier_rise"])
    if not np.isfinite(frame.iloc[:, 2:]).all().all():
        raise ValueError("Invalid permutation metrics")
    return frame, {"ap": float(base_ap), "brier": float(base_bs)}


def positive_shap(classes, explanation, raw):
    raw = cm.probability(raw)
    phi, bases = explanation.values, explanation.base_values
    if (list(classes) != [0, 1] or phi.shape != (len(raw), 8, 2)
            or bases.shape != (len(raw), 2) or not np.isfinite(phi).all()
            or not np.isfinite(bases).all()):
        raise ValueError("Invalid classes, shape or non-finite SHAP")
    error = np.abs(bases[:, 1] + phi[:, :, 1].sum(axis=1) - raw)
    if error.max() > TOL or np.ptp(bases[:, 1]) > TOL:
        raise ValueError("SHAP additivity failed")
    return phi[:, :, 1], float(bases[0, 1]), float(error.max())


def tree_shap(model, X, cases):
    import shap
    if tuple(X.columns) != FEATURE_COLUMNS or not np.isfinite(X.to_numpy()).all():
        raise ValueError("Unexpected features")
    explainer = shap.TreeExplainer(model, feature_perturbation="tree_path_dependent",
                                   model_output="raw")
    return positive_shap(model.classes_, explainer(X, check_additivity=True), cases.raw)


def contrasts(cases, effects):
    rows = []
    for name, col in zip(NAMES[3:], PHYSICAL):
        x = cases[col]
        for q, subset in enumerate((x <= x.quantile(.25), x >= x.quantile(.75))):
            rows.append(dict(feature=name, side=["low", "high"][q], n=int(subset.sum()),
                             minimum=x[subset].min(), maximum=x[subset].max(),
                             mean_phi=effects.loc[subset, name].mean()))
    return pd.DataFrame(rows)
