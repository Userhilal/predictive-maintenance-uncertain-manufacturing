"""Verified development candidate only. Never deserialize untrusted joblib files."""
import json
import platform
from importlib.metadata import version

import joblib
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.base import clone

from .baseline_config import build_baseline_estimators
from .calibrate_random_forest import ARCHIVE, OUTPUT_ROOT, positive_scores, verify_archive
from .data_loader import load_development_data, verify_development_sources
from .feature_contract import FEATURE_COLUMNS, PROJECT_ROOT, STAGE6_DIR, sha256_file
from .train_validate_baselines import validate_preconditions
from .uncertainty import THRESHOLD, probability

ATOL = 1e-12
TASK_A = OUTPUT_ROOT / "20261209T020820416532Z"
PINNED = {
    "calibration_report.json": "cba1e909a10dfad0e481e31cada3a93574bdbd2b7b1ef6c2d122ee2f3961b5ad",
    "validation_calibration_scores.csv": "82a74132766cf2570ee724806106c382a08a2950c3decaad479c752f9ee050ed",
    "train_oof_scores.csv": "26e09d3577d641057fc3cdfed12c7b576e44335fe9d6dd1385d1ac896819268a",
}
STATUS = "DEVELOPMENT_CANDIDATE_NOT_FROZEN"


def sources():
    validate_preconditions()
    baseline = verify_archive()
    if {f: sha256_file(TASK_A / f) for f in PINNED} != PINNED:
        raise ValueError("Task A fingerprint mismatch")
    a = json.loads((TASK_A / "calibration_report.json").read_text(encoding="utf8"))
    if (a["archive_sha256"] != baseline or a["calibrator_fit_partition"] != "train_oof_only"
            or a["oof_coverage"] != "exactly_once" or a["test_loaded"] is not False
            or a["test_release_authorized"] is not False
            or a["metrics"]["sigmoid"]["exploratory_threshold"]["threshold"] != THRESHOLD):
        raise ValueError("Invalid calibration provenance")
    hashes = a["development_feature_sha256"]
    if any(sha256_file(STAGE6_DIR / f) != h for f, h in hashes.items()):
        raise ValueError("Development file changed")
    return dict(baseline=baseline, task_a=PINNED, features=hashes,
                development=verify_development_sources(), sigmoid=a["sigmoid_parameters"],
                configs={f.name: sha256_file(f) for f in (PROJECT_ROOT / "configs").glob("ai4i_*.json")})


def aligned(frame, partition):
    df = frame.set_index("source_udi")
    ids = partition.udi.to_numpy()
    if not df.index.is_unique or len(df) != len(ids) or set(df.index) != set(ids):
        raise ValueError("Archived UDI mismatch")
    df = df.loc[ids]
    if not np.array_equal(df.actual_failure.to_numpy(), partition.y.to_numpy()):
        raise ValueError("Archived label mismatch")
    return df


def compare(x, reference):
    x, reference = probability(x), probability(reference)
    if x.shape != reference.shape or not np.allclose(x, reference, atol=ATOL, rtol=0):
        raise ValueError("Reproduction failed at atol 1e-12")
    return float(np.max(np.abs(x-reference)))


def environment():
    return {"python": platform.python_version(), **{
        name: version(name) for name in ("numpy", "pandas", "scikit-learn", "scipy", "joblib")
    }}


def load_candidate(directory, trusted_sha256):
    """Require an independently retained model digest before loading trusted local bytes."""
    path = directory / "candidate.joblib"
    if directory.resolve().parent != OUTPUT_ROOT.resolve() or path.is_symlink():
        raise ValueError("Local candidate only")
    if sha256_file(path) != trusted_sha256:
        raise ValueError("Candidate fingerprint mismatch")
    bundle = joblib.load(path)
    if (bundle["status"] != STATUS or bundle["versions"] != environment()
            or bundle["features"] != FEATURE_COLUMNS or bundle["sources"] != sources()
            or bundle["threshold"] != THRESHOLD):
        raise ValueError("Candidate contract mismatch")
    return bundle


def reconstruct(authorized=False, reuse=None):
    if authorized is not True:
        raise PermissionError("Explicit Task B authorization required")
    provenance = sources()
    data = load_development_data()
    t, v = data.train, data.validation
    if ((t.split, v.split, len(t.y), len(v.y), t.y.sum(), v.y.sum())
            != ("train", "validation", 6981, 1497, 231, 50)
            or {part.source_file: part.source_sha256 for part in (t, v)} != provenance["features"]
            or any(tuple(part.X.columns) != FEATURE_COLUMNS for part in (t, v))):
        raise ValueError("Development contract mismatch")
    old = pd.read_csv(ARCHIVE / "validation_predictions.csv", converters={"probability_failure": float})
    old = aligned(old[old.model_name == "random_forest"], v)
    a = aligned(pd.read_csv(TASK_A / "validation_calibration_scores.csv",
                            converters={"raw": float, "sigmoid": float}), v)
    if reuse is None:
        model = clone(build_baseline_estimators()["random_forest"]).fit(t.X, t.y)
        bundle = dict(model=model, status=STATUS, sources=provenance, versions=environment(),
                      features=FEATURE_COLUMNS, threshold=THRESHOLD)
    else:
        bundle = load_candidate(*reuse)
        model = bundle["model"]
    if len(model.estimators_) != 200:
        raise ValueError("Unexpected forest size")
    raw = positive_scores(model, v.X)
    params = provenance["sigmoid"]
    p = expit(params["coef"] * raw + params["intercept"])
    trees = np.stack([positive_scores(tree, v.X.to_numpy()) for tree in model.estimators_])
    errors = dict(raw_baseline=compare(raw, old.probability_failure),
                  raw_task_a=compare(raw, a.raw), sigmoid=compare(p, a.sigmoid),
                  tree_mean=compare(raw, trees.mean(axis=0)))
    if not np.array_equal(p >= THRESHOLD, a.sigmoid.to_numpy() >= THRESHOLD):
        raise ValueError("Decision mismatch")
    if sources() != provenance:
        raise ValueError("Source changes during verification")
    return bundle, v, raw, p, trees, errors
