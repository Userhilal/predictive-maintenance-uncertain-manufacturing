"""Owner-side v1 verification and loading. No training, scoring or release API."""
from io import BytesIO
import json
import sys

import joblib
from sklearn.ensemble import RandomForestClassifier

from scripts.check_ai4i_v1_checkout import FREEZE, authenticated, inventory
from . import academic_freeze as f

MODEL = "d7e372f2855d79fafb069697aad9ec31ea4ae12ff8c0d29c6cb0e9f0810f0a0a"


def verify():
    """Use the authenticated v1 file list, never discover Markdown at runtime."""
    payload = authenticated(f.OFFICIAL, FREEZE)
    spec = json.loads(payload)
    inventory()
    b, environment = f.evidence()
    # Check the exact frozen document and independently reconcile its dynamic inputs.
    f.verify_bytes(payload, FREEZE, spec)
    f.require(spec["candidate_id"] == f.VERSION and spec["status"] == f.STATUS
              and spec["protection"]["test_locked"] is True
              and spec["protection"]["test_release_authorized"] is False, "Frozen status")
    f.require(spec["model"]["sha256"] == MODEL == f.x.MODEL == b["candidate_sha256"]
              and spec["model"]["params"] == b["rf_parameters"]
              and spec["model"]["historical_status"] == b["status"], "Model provenance")
    f.require(spec["environment"] == environment and spec["sources"] == b["sources"],
              "Frozen evidence")
    f.require(spec["inputs"]["numeric"] == b["contract"]["numeric_fitted_original_train_only"]
              and spec["inputs"]["order"] == list(f.x.FEATURE_COLUMNS)
              and spec["inputs"]["dtypes"] == f.DTYPES, "Frozen inputs")
    f.require(all(spec["sigmoid"][k] == v for k, v in f.COEFFICIENTS.items())
              and spec["primary"]["threshold"] == f.u.THRESHOLD
              and spec["complementary"]["distance_max"] == f.r.BOUNDARY
              and spec["shap"]["reference"] == f.REFERENCE
              and spec["final_protocol"]["sha256"] == f.sha256_file(f.G), "Frozen choices")
    return spec


def _read_model():
    directory = f.x.B
    f.require(not directory.is_symlink() and directory.resolve().parent == f.x.cm.OUTPUT_ROOT.resolve(),
              "Candidate directory")
    # The loader only sees an immutable snapshot authenticated against the fixed pin.
    data = authenticated(directory / "candidate.joblib", MODEL)
    return joblib.load(BytesIO(data))


def load_candidate():
    spec = verify()
    bundle = _read_model()
    rf = bundle["model"]
    f.require(bundle["status"] == f.x.cm.STATUS and bundle["versions"] == f.x.cm.environment()
              and bundle["features"] == f.x.FEATURE_COLUMNS and bundle["sources"] == spec["sources"]
              and bundle["threshold"] == f.u.THRESHOLD, "Candidate contract")
    f.require(type(rf) is RandomForestClassifier and list(rf.classes_) == [0, 1]
              and len(rf.estimators_) == 200 and list(rf.feature_names_in_) == spec["inputs"]["order"]
              and json.loads(json.dumps(rf.get_params())) == spec["model"]["params"], "RF contract")
    return bundle


if __name__ == "__main__":
    sys.addaudithook(f.protect_files)
    load_candidate()
    print(f.VERSION, "verified and loaded without scoring")
