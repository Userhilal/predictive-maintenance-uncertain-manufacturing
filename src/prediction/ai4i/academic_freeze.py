"""Internal academic freeze. Validation only. No release or training path."""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import distributions
import json
from pathlib import Path
import subprocess
import sys
import tomllib

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.ensemble import RandomForestClassifier

from . import robustness as r
from . import uncertainty as u
from .evaluate_uncertainty import protect_files, write_json
from .feature_contract import PROJECT_ROOT as ROOT, sha256_file, load_source_contract
from .robustness import x

VERSION = "ai4i-rf-sigmoid-v1.0.0"
STATUS = "FROZEN_ACADEMIC_CANDIDATE_TEST_LOCKED"
OFFICIAL = ROOT / "freezes/ai4i/ai4i-rf-sigmoid-v1.0.0.json"
E = ROOT / "reports/ai4i/step513_local/task_e_20261215T034359901551Z"
E_HASH = "1962cd28da226caff5054baea6ed224a173ae043a6d881a05dd9b4b3665aa9de"
F = ROOT / "docs/modeling/ai4i_step513_task_f_protocol.md"
G = ROOT / "docs/modeling/ai4i_step513_task_g_protocol.md"
COEFFICIENTS = {"coef": 8.502521599874305, "intercept": -5.964236375404795, "C": 100.0}
REFERENCE = 0.500459819510099
DTYPES = ["int64"]*3 + ["float64"]*5


def require(condition, message):
    if not condition:
        raise ValueError(message)


def environment():
    packages = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf8"))["package"]
    locked = {}
    for item in packages:
        locked.setdefault(item["name"], []).append(item["version"])
    installed = {p.name.lower().replace("_", "-"): p.version for p in distributions()}
    for key, version in installed.items():
        require(version in locked.get(key, []), "Unexpected distribution " + key)
    require(installed.get("shap") == "0.51.0" and sys.version_info[:3] == (3, 11, 9),
            "Frozen runtime mismatch")
    return {"python": "3.11.9", "locked_all_platforms": locked, "installed": installed,
            "lock_sha256": sha256_file(ROOT / "uv.lock"), "groups": ["dev", "plots", "explain"]}


def evidence():
    """Authenticate the complete chain without deserializing anything."""
    require(sha256_file(E / "provenance.json") == E_HASH, "E manifest mismatch")
    e = json.loads((E / "provenance.json").read_bytes())
    require((e["candidate"], e["task_b"], e["task_cd"]) == (x.MODEL, x.MANIFEST, r.DIGEST),
            "Historical trust anchors")
    for root, key in [(E, "output_sha256"), (ROOT, "code_sha256")]:
        for name, digest in e[key].items():
            require(sha256_file(root / name) == digest, "E input/output mismatch " + name)
    cd, b = r.verify_cd(), x.check_inputs()
    sources = x.cm.sources()
    require(sources == b["sources"] == cd["sources"] == e["sources"], "Source mismatch")
    require(b["contract"] == load_source_contract(), "Feature contract mismatch")
    require(sources["sigmoid"] == COEFFICIENTS and u.THRESHOLD == .16
            and r.BOUNDARY == .15076093003084715 and x.TOL == 1e-8 and x.cm.ATOL == 1e-12,
            "Frozen choices mismatch")
    require(b["fit_count"] == 1 and b["status"] == x.cm.STATUS and
            x.cm.environment() == e["versions"], "Model provenance")
    env = environment()
    for key, version in e["analysis"].items():
        require(env["installed"].get(key) == version, "Analysis dependency " + key)
    return b, env


def decisions(p):
    p = u.probability(p)
    binary = p >= u.THRESHOLD
    review = np.abs(p-u.THRESHOLD) <= r.BOUNDARY
    return binary, np.where(review, "REVIEW", np.where(binary, "ALERT", "NORMAL"))


def check_features(X, contract):
    require(tuple(X.columns) == x.FEATURE_COLUMNS and len(X) > 0
            and X.dtypes.astype(str).tolist() == DTYPES, "Order or type")
    require(np.isfinite(X.to_numpy()).all(), "Missing or non-finite")
    one_hot = X.iloc[:, :3].to_numpy()
    require(np.isin(one_hot, [0, 1]).all() and (one_hot.sum(axis=1) == 1).all(), "One-hot")
    physical = []
    for key in x.PHYSICAL:
        spec = contract[key]
        physical.append(X[spec["derived_feature_name"]].to_numpy()
                        * spec["train_only_population_std"] + spec["train_only_mean"])
    values = np.column_stack(physical)
    # Inverting the stored standardization may introduce tiny roundoff at zero.
    require(np.isfinite(values).all() and (values[:, :4] > 0).all()
            and (values[:, 4] >= -1e-12).all(), "Invalid physical domain")
    flags = pd.DataFrame(index=X.index)
    for j, key in enumerate(x.PHYSICAL):
        s = contract[key]
        flags[key] = ((values[:, j] < s["train_only_min_observed"]-1e-12)
                      | (values[:, j] > s["train_only_max_observed"]+1e-12))
    gap = values[:, 1]-values[:, 0]
    flags["thermal_gap"] = (gap < 7.6-1e-12) | (gap > 12.1+1e-12)
    return flags


def manifest(b, env):
    prior = json.loads((E / "provenance.json").read_bytes())["code_sha256"]
    files = [ROOT / name for name in prior if name.startswith("src/")]
    files += [Path(__file__), F, G, ROOT / "pyproject.toml",
             ROOT / ".python-version"]
    files.extend(p for p in F.parent.glob("ai4i_step51*.md") if "task_f" not in p.name
                 and "task_g" not in p.name)
    return dict(
        schema_version=1, candidate_id=VERSION, status=STATUS, date="2026-12-15",
        scope="Internal academic evaluation of the publisher-synthetic AI4I benchmark",
        protection=dict(test_locked=True, test_release_authorized=False, supervisor_signoff=False,
                        final_evaluation_performed=False, deployment_approved=False,
                        policy="configs/ai4i_test_access_policy.json"),
        model=dict(estimator="sklearn.ensemble.RandomForestClassifier",
                   path=(x.B / "candidate.joblib").relative_to(ROOT).as_posix(),
                   sha256=x.MODEL, historical_status=b["status"], params=b["rf_parameters"],
                   training_partition="train", rows=6981, failures=231, classes=[0, 1],
                   weight_formula="n_train / (2 * class_count)"),
        inputs=dict(order=list(x.FEATURE_COLUMNS), dtypes=DTYPES, one_hot=["H", "L", "M"],
                    constraints="Exactly one active 0/1 indicator. Reject missing, invalid or nonfinite inputs.",
                    numeric=b["contract"]["numeric_fitted_original_train_only"],
                    physical_order=x.PHYSICAL, resolution=[0.1, 0.1, 1, 0.1, 1],
                    standardization="(measurement - train_only_mean) / train_only_population_std",
                    domain="Kelvin, rpm and Nm positive in this regime. Wear >= 0. No imputation or clipping.",
                    support="Flag Train marginal departures and process-air outside [7.6,12.1] K.",
                    trace_only="UDI", excluded=["Product ID", "Machine failure", *x.FLAGS]),
        sigmoid=dict(**COEFFICIENTS, positive_label=1, target="Machine failure",
                     fitted_on="train_oof_only", formula="expit(coef * mean_tree_p1 + intercept)"),
        primary=dict(threshold=u.THRESHOLD, operator=">=", output="binary", selection="Validation F2"),
        complementary=dict(distance_max=r.BOUNDARY, dtype="float64",
                           order=["abs(p - 0.16) <= distance_max => REVIEW", "p >= 0.16 => ALERT", "else NORMAL"],
                           pending_unresolved=True, batch_quota=False, high_alert_suppression=False,
                           future_confirmation="Separate technical check before costly action, unevaluated"),
        uncertainty=dict(entropy="-p log2(p) - (1-p) log2(1-p), 0 log 0 = 0",
                         dispersion="std(tree_p1, ddof=0) over 200 raw trees",
                         distance="abs(p - 0.16)", implementation="uncertainty.diagnostics"),
        shap=dict(version="0.51.0", explainer="TreeExplainer", feature_perturbation="tree_path_dependent",
                  model_output="raw", class_index=1, reference=REFERENCE, reference_source="Train node weights",
                  atol=x.TOL, rtol=0, additive_scale="RF probability only"),
        score_tolerance=dict(atol=x.cm.ATOL, rtol=0), environment=env, sources=b["sources"],
        history=dict(baseline=x.cm.ARCHIVE.name, A=x.cm.TASK_A.name,
                     B=[x.B.name, x.MANIFEST], CD=[r.CD.name, r.DIGEST], E=[E.name, E_HASH]),
        file_sha256={p.relative_to(ROOT).as_posix(): sha256_file(p) for p in files},
        final_protocol=dict(path=G.relative_to(ROOT).as_posix(), sha256=sha256_file(G), version="1.0.0"),
        limitations=["Reused Validation, 50 failures", "No exact epistemic/aleatoric decomposition",
                     "SHAP is associative", "Measurement sensitivity including 15 automatic misses",
                     "Fixed review load 105 to 218 in E", "High false alerts can escape review"])


def encoded(spec):
    return (json.dumps(spec, indent=2, sort_keys=True, allow_nan=False)+"\n").encode("utf8")


def validate_validation(spec):
    bundle, X, cases, old, _, contract, errors = r.inputs()
    rf = bundle["model"]
    require(type(rf) is RandomForestClassifier and list(rf.classes_) == [0, 1]
            and list(rf.feature_names_in_) == spec["inputs"]["order"]
            and json.loads(json.dumps(rf.get_params())) == spec["model"]["params"],
            "Estimator parameter mismatch")
    flags = check_features(X, contract)
    scores = r.predict(bundle, X)
    for key in scores:
        errors[key+"_f"] = x.cm.compare(scores[key], cases[key])
    p = scores.sigmoid.to_numpy()
    x.cm.compare(p, expit(COEFFICIENTS["coef"]*scores.raw + COEFFICIENTS["intercept"]))
    binary, outcome = decisions(p)
    pending = outcome == "REVIEW"
    y = cases.actual_failure.to_numpy()
    require(np.array_equal(binary, old.alert) and np.array_equal(pending, old.pending_10)
            and np.array_equal(pending, cases.rank_distance <= 149)
            and np.array_equal(outcome[~pending] == "ALERT", binary[~pending]), "Decision mismatch")
    cells = 2*y.astype(int)+binary
    require(np.array_equal(np.array(u.CELLS)[cells], cases.cell), "B decision mismatch")
    counts = dict(binary=np.bincount(cells, minlength=4).tolist(),
                  automatic=np.bincount(cells[~pending], minlength=4).tolist(),
                  pending=np.bincount(y[pending].astype(int), minlength=2).tolist())
    require(counts == dict(binary=[1406, 41, 9, 41], automatic=[1291, 23, 0, 34],
                           pending=[133, 16]), "Counts mismatch")
    phi, base, err = x.tree_shap(rf, X, scores)
    delta = float(np.abs(phi-old[["phi_"+k for k in x.NAMES]].to_numpy()).max())
    require(abs(base-REFERENCE) <= x.TOL and delta <= x.TOL, "Historical SHAP mismatch")
    return dict(candidate_id=VERSION, status=STATUS, rows=len(X), failures=int(y.sum()),
                fits=0, test_loaded=False, test_scored=False, max_errors=errors,
                cell_order=list(u.CELLS), pending_order=["normal", "failure"], counts=counts,
                binary_disagreements=0, review_disagreements=0, review_rows=int(pending.sum()),
                flagged_rows=int(flags.any(axis=1).sum()), shap_reference=base,
                shap_additivity_max=err, shap_history_max=delta, contributions=phi.size)


def verify_bytes(payload, trusted, expected):
    require(hashlib.sha256(payload).hexdigest() == trusted, "Manifest SHA-256 mismatch")
    require(payload == encoded(expected), "Manifest content mismatch")


def run(*, create=False, trusted=None):
    require((create is True and trusted is None) or (create is False and bool(trusted)),
            "Explicit freeze or pinned verification required")
    if create and OFFICIAL.exists():
        raise FileExistsError(OFFICIAL)
    spec = manifest(*evidence())
    payload = encoded(spec) if create else OFFICIAL.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    verify_bytes(payload, digest if create else trusted, spec)
    validation = validate_validation(spec)
    verify_bytes(payload, digest, manifest(*evidence()))
    if create:
        with OFFICIAL.open("xb") as f:
            f.write(payload)
    verify_bytes(OFFICIAL.read_bytes(), digest, spec)
    folder = x.cm.OUTPUT_ROOT / ("task_f_"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    folder.mkdir(exist_ok=False)
    report = folder / "verification.json"
    write_json(report, dict(**validation, manifest_sha256=digest, unchanged_evidence=True,
                            git_head=subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                           cwd=ROOT, text=True).strip()))
    print(digest, report, sha256_file(report), validation)
    return validation


if __name__ == "__main__":
    sys.addaudithook(protect_files)
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--create-internal-freeze", action="store_true")
    action.add_argument("--verify-sha256")
    opt = parser.parse_args()
    run(create=opt.create_internal_freeze, trusted=opt.verify_sha256)
