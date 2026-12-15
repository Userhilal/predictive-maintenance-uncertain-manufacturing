"""G1 software fixtures only. No holdout reader."""
import json
import subprocess
from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest

from src.prediction.ai4i import evaluate_frozen_model as g


@pytest.fixture
def ledger(monkeypatch, tmp_path):
    monkeypatch.setattr(g, "ROOT", tmp_path)
    monkeypatch.setattr(g, "LEDGER", tmp_path / "reservation")
    return g.LEDGER


@pytest.mark.parametrize("ref", [None, "", "AI4I-G2-v1.0.0-001", "../approval.json", True])
def test_denied_before_io(ref, ledger, monkeypatch):
    protected = Mock(side_effect=AssertionError)
    monkeypatch.setattr(g, "protected_access", protected)
    monkeypatch.setattr(g, "preflight", protected)
    with pytest.raises(PermissionError):
        g.final(ref)
    protected.assert_not_called()
    assert not ledger.exists()
    assert len(list(g.ROOT.glob("g1_refusal_*/denied.json"))) == 1


def test_no_connector():
    assert not g.RELEASES
    with pytest.raises((PermissionError, ValueError)):
        g.protected_access({})


@pytest.mark.parametrize("file", [g.f.OFFICIAL, g.f.x.B/"candidate.joblib", g.f.G, g.access_policy.POLICY_PATH])
def test_bad_digest_before_load(file, monkeypatch):
    mapping = {g.f.OFFICIAL: g.FREEZE, g.f.G: g.PROTOCOL,
               g.f.x.B/"candidate.joblib": g.MODEL, g.access_policy.POLICY_PATH: g.POLICY}
    mapping[file] = "0"*64
    monkeypatch.setattr(g, "sha256_file", mapping.__getitem__)
    monkeypatch.setattr(g.f.x.cm, "load_candidate", Mock(side_effect=AssertionError))
    with pytest.raises(ValueError, match="Trust anchor"):
        g.preflight()


def test_scoring_contract(monkeypatch):
    # Test the scoring interface without the owner's private Stage 6 JSON.
    from scripts.check_ai4i_v1_checkout import authenticated
    spec = json.loads(authenticated(g.f.OFFICIAL, g.FREEZE))
    contract = {"numeric_fitted_original_train_only": spec["inputs"]["numeric"]}
    monkeypatch.setattr(g.f, "load_source_contract", lambda: contract)
    X = pd.DataFrame([[1, 0, 0]+[0.]*5]*2, columns=g.f.x.FEATURE_COLUMNS, index=[10, 20])
    y = pd.Series([0, 1], index=X.index)
    model = Mock(spec=["classes_", "predict_proba"], classes_=[0, 1])
    model.predict_proba.return_value = np.array([[1., 0.], [0., 1.]])
    bundle = {"model": model}
    p, _ = g.score(bundle, X, y, X.index)
    np.testing.assert_allclose(p, g.expit(np.array([0, 8.502521599874305])-5.964236375404795))
    for bad in (X.iloc[:, ::-1], X.iloc[::-1], X.assign(type_L=1), X.assign(type_H=np.nan)):
        with pytest.raises(ValueError):
            g.score(bundle, bad, y, X.index)
    model.predict_proba.assert_called_once()


@pytest.mark.parametrize("failure", ["BEFORE_ACCESS", "ACCESS_POSSIBLE", "AFTER_OPEN", "digest", None])
def test_transaction(ledger, monkeypatch, failure):
    fake = g.ROOT/"fixture.txt"
    fake.write_text("mock")
    record = dict(source_attestation=g.sha256_file(fake), expected_rows=2, expected_failures=1)
    monkeypatch.setattr(g, "authorization", lambda ref: record)
    monkeypatch.setattr(g, "preflight", lambda: dict(utc="mock"))
    monkeypatch.setattr(g.f.x.cm, "load_candidate", Mock(
        side_effect=RuntimeError if failure == "BEFORE_ACCESS" else None))
    monkeypatch.setattr(g, "score", lambda *args: ([.1, .8], {}))

    def open_fixture(mark):
        if failure == "ACCESS_POSSIBLE":
            raise RuntimeError
        with fake.open() as stream:
            mark()
            if failure == "AFTER_OPEN":
                raise RuntimeError
            assert stream.read() == "mock"
        digest = "bad" if failure == "digest" else g.sha256_file(fake)
        return None, pd.Series([0, 1]), [1, 2], digest

    adapter = Mock(return_value=open_fixture)
    monkeypatch.setattr(g, "protected_access", adapter)
    monkeypatch.setattr(g.reports, "render", lambda dest, *args: (dest/"provenance.json").write_text("{}"))
    if failure:
        with pytest.raises((ValueError, RuntimeError)):
            g.single_pass("fixture")
        log = json.loads((ledger/"failure.json").read_bytes())
        assert log["phase"] == ("AFTER_OPEN" if failure == "digest" else failure)
        assert not (ledger/"04_scored.json").exists()
    else:
        g.single_pass("fixture")
        assert (ledger/"05_complete.json").exists()
    with pytest.raises(FileExistsError):
        g.single_pass("another")
    adapter.assert_called_once()


def test_local_report(tmp_path):
    rpt = g.reports
    data = rpt.render(tmp_path, rpt.CONTROL, [1, 2], [0, 0], [.16, .16], {})
    assert data["curves"] == {} and len(data["calibration"]) == 1
    assert data["counts"]["pending"] == 2
    assert data["rates"]["selective_risk"] is None
    assert rpt.CONTROL in (tmp_path/"aggregate.md").read_text(encoding="utf8")
    (tmp_path/"private.csv").write_text("changed")
    with pytest.raises(ValueError, match="digest"):
        rpt.verify_report(tmp_path)


def test_git_exclusion():
    for path in [g.LEDGER/"report_mock/private.csv", g.ROOT/"g1_control_mock/private.csv"]:
        subprocess.run(["git", "check-ignore", "-q", str(path.relative_to(g.f.ROOT))],
                       cwd=g.f.ROOT, check=True)
