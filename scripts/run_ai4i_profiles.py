"""Explicit public or full owner test profile. No silently skipped checks."""
import argparse
import os
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = [
    "test_ai4i_v1_portability.py",
    "test_ai4i_final_metrics.py",
    "test_ai4i_final_readiness.py",
    *["test_ai4i_inference.py::test_" + name for name in (
        "physical_contract", "invalid", "missing_or_path", "support_is_a_warning",
        "boundaries", "locked_and_private", "locked_dependency_closure")],
    *["test_ai4i_academic_freeze.py::test_" + name for name in (
        "official_integrity_and_exclusive_creation", "manifest_rejects_tampering",
        "binary_and_abstention", "lower_binary64_plateau", "upper_boundary",
        "invalid_probability", "protection_and_exclusion")],
]


class Mandatory:
    def __init__(self):
        self.skipped = []

    def pytest_runtest_logreport(self, report):
        if report.skipped:
            self.skipped.append(report.nodeid)

    def pytest_collectreport(self, report):
        if report.skipped:
            self.skipped.append(report.nodeid)


def public_guard(event, args):
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path = Path(os.path.abspath(os.fsdecode(args[0])))
        if any(path.is_relative_to(ROOT / folder) for folder in ("data", "reports")):
            raise PermissionError("Public checks cannot open private evidence")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=["public", "owner"])
    args = parser.parse_args()
    os.chdir(ROOT)
    mandatory = Mandatory()
    selection = []
    if args.profile == "public":
        sys.addaudithook(public_guard)
        selection = ["tests/prediction/" + name for name in PUBLIC]
    result = pytest.main(["-q", "--tb=short", "-p", "no:cacheprovider", *selection],
                         plugins=[mandatory])
    if mandatory.skipped:
        print("Required checks skipped:", *mandatory.skipped, file=sys.stderr)
        return 1
    return int(result)


if __name__ == "__main__":
    sys.exit(main())
