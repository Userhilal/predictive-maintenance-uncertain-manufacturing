"""Public S3-S11 checks with no dependency on owner data."""
from pathlib import Path
import os
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
TESTS = [
    "tests/preprocessing/test_scania_s3.py",
    "tests/prediction/test_scania_s4.py",
    "tests/prediction/test_scania_temporal.py",
    "tests/prediction/test_scania_validation_schema_audit.py",
    "tests/prediction/test_scania_interval_calibration.py",
    "tests/prediction/test_scania_power_calibration_validation.py",
    "tests/prediction/test_scania_random_landmark_training.py",
    "tests/prediction/test_scania_release_readiness.py",
    "tests/prediction/test_scania_discrimination_audit.py",
    "tests/prediction/test_scania_paired_ranking_capacity.py",
    "tests/prediction/test_scania_one_shot_release_gates.py",
    "tests/prediction/test_scania_train_only_interval_feasibility.py",
    "tests/prediction/test_scania_calibration_fold_robustness.py",
    "tests/prediction/test_scania_prevalence_sensitivity.py",
]


def verify_checkout():
    crlf = ("prepare_scania", "audit_scania_cutoffs", "audit_scania_horizon48",
            "build_scania_training_manifest", "profile_scania_trainfit_sensors",
            "review_scania_sensor_profile", "create_scania_model_input_contract")
    lf = ("bundle checkpoint diagnostics figures inference loader metrics recurrent "
          "report run sprint temporal train_temporal uncertainty validation_schema_audit interval_calibration "
          "power_calibration_validation survival_uncertainty_audit train_survival_random_landmark "
          "train_only_interval_feasibility calibration_fold_robustness prevalence_sensitivity verify_sprint").split()
    expected = {f"src/preprocessing/{name}.py": "crlf" for name in crlf}
    expected.update({f"src/prediction/scania/{name}.py": "lf" for name in lf})
    expected["src/preprocessing/scania_s3.py"] = "lf"
    expected["docs/modeling/scania_s4_protocol.md"] = "lf"
    expected["scripts/scania_release_readiness.py"] = "lf"
    expected["docs/modeling/scania_release_readiness.md"] = "lf"
    expected["scripts/scania_discrimination_audit.py"] = "lf"
    expected["docs/modeling/scania_discrimination_audit.md"] = "lf"
    expected["scripts/scania_paired_ranking_capacity.py"] = "lf"
    expected["docs/modeling/scania_paired_ranking_capacity.md"] = "lf"
    expected["configs/scania_one_shot_acceptance_proposal_v1.json"] = "lf"
    expected["scripts/scania_one_shot_release_gates.py"] = "lf"
    expected["docs/modeling/scania_one_shot_release_gates.md"] = "lf"
    expected["docs/modeling/scania_train_only_interval_feasibility.md"] = "lf"
    expected["docs/modeling/scania_calibration_fold_robustness.md"] = "lf"
    expected["docs/modeling/scania_prevalence_sensitivity.md"] = "lf"
    listing = subprocess.check_output(["git", "ls-files", "--eol", "--", *expected], text=True)
    seen = set()
    for line in listing.splitlines():
        fields, name = line.split("\t", 1)
        eol = expected[name]
        if fields.split() != ["i/lf", "w/" + eol, "attr/text", "eol=" + eol]:
            raise RuntimeError(line)
        blob = subprocess.check_output(["git", "show", "HEAD:" + name])
        if eol == "crlf":
            blob = blob.replace(b"\n", b"\r\n")
        if (ROOT / name).read_bytes() != blob:
            raise RuntimeError("Checkout differs from expected bytes: " + name)
        seen.add(name)
    if seen != set(expected):
        raise RuntimeError("Missing tracked sources")
    print("Verified checkout bytes and effective attributes:", len(seen))


def guard(event, args):
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path = Path(os.path.abspath(os.fsdecode(args[0])))
        if any(path.is_relative_to(ROOT / d) for d in ("data", "reports")):
            raise PermissionError("Private project data forbidden")


class Required:
    def __init__(self):
        self.passed = set()
        self.invalid = []

    def pytest_runtest_logreport(self, report):
        if report.skipped or hasattr(report, "wasxfail"):
            self.invalid.append(report.nodeid)
        elif report.when == "call" and report.passed:
            self.passed.add(report.nodeid)

    def pytest_collectreport(self, report):
        if report.skipped:
            self.invalid.append(report.nodeid)


if __name__ == "__main__":
    if sys.version_info[:3] != (3, 11, 9):
        raise SystemExit("Python 3.11.9 required")
    os.chdir(ROOT)
    sys.addaudithook(guard)
    verify_checkout()
    required = Required()
    result = pytest.main(["-q", "-p", "no:cacheprovider", *TESTS], plugins=[required])
    if required.invalid or len(required.passed) < 182:
        raise SystemExit(f"Public profile incomplete: {len(required.passed)} passed, {required.invalid}")
    raise SystemExit(result)
