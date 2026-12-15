"""Task F locked contract. No holdout data or release capability."""
import hashlib
import subprocess
import sys

import numpy as np
import pytest
from sklearn.ensemble import RandomForestClassifier

from src.prediction.ai4i import academic_freeze as f

TRUSTED = "8bc4976f4a7daf32de30c560304e3d79571dd2982dc04d2de2ae831026b3dd46"


def test_official_integrity_and_exclusive_creation():
    assert f.sha256_file(f.OFFICIAL) == TRUSTED
    with pytest.raises(FileExistsError):
        f.run(create=True)
    payload = f.OFFICIAL.read_bytes()
    import json
    obj = json.loads(payload)
    assert obj["candidate_id"] == f.VERSION
    assert obj["status"] == "FROZEN_ACADEMIC_CANDIDATE_TEST_LOCKED"
    assert obj["protection"]["test_locked"] and not obj["protection"]["test_release_authorized"]
    assert obj["final_protocol"]["sha256"] == f.sha256_file(f.G)
    assert obj["model"]["sha256"] == f.x.MODEL
    assert obj["model"]["params"]["n_estimators"] == 200


def test_local_attestation():
    import json
    report = f.ROOT / "reports/ai4i/step513_local/task_f_20261215T040334798915Z/verification.json"
    if not report.exists():
        pytest.skip("Owner-local attestation unavailable")
    assert f.sha256_file(report) == "64cd5715548b806f6fe0db5c867ca177a30abc839683102ade92fab6f74c72c8"
    result = json.loads(report.read_bytes())
    assert result["manifest_sha256"] == TRUSTED
    assert not (result["test_loaded"] or result["test_scored"] or result["fits"])


def test_manifest_rejects_tampering():
    data = {"status": f.STATUS}
    content = f.encoded(data)
    digest = hashlib.sha256(content).hexdigest()
    f.verify_bytes(content, digest, data)
    with pytest.raises(ValueError, match="SHA-256"):
        f.verify_bytes(content+b" ", digest, data)
    with pytest.raises(ValueError, match="content"):
        f.verify_bytes(content, digest, {})


def test_unauthorized_and_corrupt_inputs_before_deserialization(monkeypatch):
    monkeypatch.setattr(f.x.cm.joblib, "load", lambda *a: pytest.fail("deserialization"))
    with pytest.raises(ValueError, match="Explicit"):
        f.run()
    monkeypatch.setattr(f, "E_HASH", "wrong")
    with pytest.raises(ValueError, match="E manifest"):
        f.evidence()


def test_binary_and_abstention():
    p = np.array([0, np.nextafter(.16, 0), .16, np.nextafter(.16, 1), 1])
    binary, policy = f.decisions(p)
    assert binary.tolist() == [False, False, True, True, True]
    assert policy.tolist() == ["NORMAL", "REVIEW", "REVIEW", "REVIEW", "ALERT"]


def test_lower_binary64_plateau():
    lo = .16 - .15076093003084715
    # The immediately lower float still subtracts to exactly the same distance.
    below = np.nextafter(lo, 0.)
    assert abs(below-.16) == f.r.BOUNDARY
    assert list(f.decisions([below, lo, np.nextafter(lo, 1.)])[1]) == ["REVIEW"]*3
    edge = lo - 7*np.spacing(lo)
    assert list(f.decisions([np.nextafter(edge, 0.), edge])[1]) == ["NORMAL", "REVIEW"]


def test_upper_boundary():
    hi = .16 + .15076093003084715
    assert abs(hi-.16) == f.r.BOUNDARY
    assert list(f.decisions([np.nextafter(hi, 0.), hi, np.nextafter(hi, 1.)])[1]) == [
        "REVIEW", "REVIEW", "ALERT"]


@pytest.mark.parametrize("bad", [[np.nan], [np.inf], [-1e-10], [1.01], [], [[.16]]])
def test_invalid_probability(bad):
    with pytest.raises(ValueError):
        f.decisions(bad)


@pytest.fixture(scope="module")
def validation():
    return f.x.cm.load_development_data().validation.X, f.load_source_contract()[
        "numeric_fitted_original_train_only"]


def test_contract(validation):
    X, spec = validation
    assert not f.check_features(X, spec).any().any()
    small = X.iloc[:2].copy()
    for bad in (small.iloc[:, ::-1], small.assign(UDI=1), small.astype(float)):
        with pytest.raises(ValueError):
            f.check_features(bad, spec)
    for column, value in [(3, np.nan), (5, np.inf), (7, -10.), (6, -10.), (3, -500.)]:
        bad = small.copy()
        bad.iloc[0, column] = value
        with pytest.raises(ValueError):
            f.check_features(bad, spec)
    for hot in [[0, 0, 0], [1, 1, 0], [0, 2, 0]]:
        bad = small.copy()
        bad.iloc[0, :3] = hot
        with pytest.raises(ValueError):
            f.check_features(bad, spec)
    small.iloc[0, 3] = 5.
    before = small.copy()
    assert f.check_features(small, spec).iloc[0, 0]
    assert small.equals(before)


def test_protection_and_exclusion():
    for name in ["ai4i_test_features.csv", "ai4i_test_eligible_udi_assignments.csv",
                 "ai4i2020.csv", "test.csv"]:
        with pytest.raises(PermissionError):
            f.protect_files("open", (name,))
    for name in [f.x.B / "candidate.joblib", f.x.cm.OUTPUT_ROOT / "task_f_check/verification.json"]:
        subprocess.run(["git", "check-ignore", "-q", str(name)], check=True, cwd=f.ROOT)
    assert not subprocess.check_output(["git", "ls-files", str(f.x.cm.OUTPUT_ROOT)], cwd=f.ROOT)


def test_frozen_behavior_no_training(monkeypatch):
    active = [True]

    def guard(event, args):
        if active[0]:
            f.protect_files(event, args)

    sys.addaudithook(guard)
    try:
        monkeypatch.setattr(RandomForestClassifier, "fit", lambda *a, **k: pytest.fail("RF fit"))
        monkeypatch.setattr(f.x.cm, "build_baseline_estimators", lambda: pytest.fail("new model"))
        spec = f.manifest(*f.evidence())
        f.verify_bytes(f.OFFICIAL.read_bytes(), TRUSTED, spec)
        result = f.validate_validation(spec)
        assert max(result["max_errors"].values()) <= 1e-12
        assert result["contributions"] == 1497*8
        assert result["shap_history_max"] <= 1e-8 and result["shap_additivity_max"] <= 1e-8
        assert result["counts"]["binary"] == [1406, 41, 9, 41]
        assert result["counts"]["automatic"] == [1291, 23, 0, 34]
        assert result["counts"]["pending"] == [133, 16]
        assert result["review_rows"] == 149 and not result["test_loaded"]
    finally:
        active[0] = False
