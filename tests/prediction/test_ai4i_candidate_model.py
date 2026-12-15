"""Read-only checks using development data, no model fitting."""
from types import SimpleNamespace
import builtins
import io
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.prediction.ai4i import candidate_model as c
from src.prediction.ai4i import evaluate_uncertainty as run_b


def test_opt_in(monkeypatch):
    monkeypatch.setattr(c, "sources", lambda: pytest.fail("Premature access"))
    with pytest.raises(PermissionError):
        c.reconstruct()
    with pytest.raises(PermissionError):
        run_b.run()


@pytest.mark.parametrize("name", ["ai4i_test_features.csv", "ai4i_test_eligible_udi_assignments.csv",
                                  "ai4i2020.csv", "test.csv", "scania_official_test_vehicle_targets.csv"])
def test_cli_guard(name):
    with pytest.raises(PermissionError):
        run_b.protect_files("open", (name,))
    run_b.protect_files("open", ("ai4i_test_access_policy.json",))


def test_bad_archive(monkeypatch):
    monkeypatch.setattr(c, "PINNED", {"calibration_report.json": "invalid"})
    with pytest.raises(ValueError, match="fingerprint"):
        c.sources()


def test_no_protected_reads(monkeypatch):
    def guard(original):
        def checked(file, *args, **kwargs):
            if isinstance(file, (str, bytes, os.PathLike)):
                name = Path(os.fsdecode(file)).name.lower()
                if name != "ai4i_test_access_policy.json" and (
                        name.startswith(("ai4i_test_", "scania_")) or name == "ai4i2020.csv"):
                    pytest.fail("Protected read")
            return original(file, *args, **kwargs)
        return checked

    for module in (builtins, io, os):
        monkeypatch.setattr(module, "open", guard(module.open))
    # Stop just before estimator construction after all input validation.
    class Stop(Exception):
        pass

    def stop():
        raise Stop

    monkeypatch.setattr(c, "build_baseline_estimators", stop)
    with pytest.raises(Stop):
        run_b.run(True)


def test_reorder_and_reject_identity_or_label_changes():
    df = pd.read_csv(c.TASK_A / "validation_calibration_scores.csv")
    v = SimpleNamespace(udi=df.source_udi, y=df.actual_failure)
    assert list(c.aligned(df.iloc[::-1], v).index) == list(v.udi)
    for invalid in (df.iloc[1:], pd.concat([df, df.iloc[:1]]),
                    df.assign(actual_failure=1-df.actual_failure)):
        with pytest.raises(ValueError):
            c.aligned(invalid, v)


def test_strict_tolerance():
    assert c.compare([.5], [.5 + 1e-13]) < 1e-12
    for ref in ([.5 + 2e-12], [.5, .5], [np.nan]):
        with pytest.raises(ValueError):
            c.compare([.5], ref)


def test_bad_digest_before_deserialization(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "OUTPUT_ROOT", tmp_path.parent)
    (tmp_path / "candidate.joblib").write_bytes(b"invalid")
    with pytest.raises(ValueError, match="fingerprint"):
        c.load_candidate(tmp_path, "wrong")
