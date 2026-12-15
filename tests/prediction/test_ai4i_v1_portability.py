"""Public controls. Only synthetic bytes and tracked files are used here."""
from hashlib import sha256
from io import BytesIO
from unittest.mock import Mock

import pytest

from scripts import check_ai4i_v1_checkout as checkout
from src.prediction.ai4i import frozen_v1 as v


def test_checkout():
    assert checkout.check() == 50


def test_closed_inventory(tmp_path):
    rows = checkout.inventory()
    for name in [*rows, checkout.INVENTORY]:
        file = tmp_path / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes((checkout.ROOT / name).read_bytes())
    extra = tmp_path / "docs/modeling/ai4i_step513_unrelated.md"
    extra.write_bytes(b"unrelated")
    assert checkout.inventory(tmp_path) == rows
    for eol in ("crlf", "lf"):
        path = tmp_path / next(k for k, row in rows.items() if row["local_eol"] == eol)
        data = path.read_bytes()
        changed = data.replace(b"\r\n", b"\n") if eol == "crlf" else data.replace(b"\n", b"\r\n")
        assert data != changed
        path.write_bytes(changed)
        with pytest.raises(ValueError, match="integrity"):
            checkout.inventory(tmp_path)
        path.write_bytes(data)


@pytest.fixture
def sample(tmp_path, monkeypatch):
    directory = tmp_path / "fixture"
    directory.mkdir()
    path = directory / "candidate.joblib"
    path.write_bytes(b"authenticated fixture")
    monkeypatch.setattr(v.f.x.cm, "OUTPUT_ROOT", tmp_path)
    monkeypatch.setattr(v.f.x, "B", directory)
    monkeypatch.setattr(v, "MODEL", sha256(path.read_bytes()).hexdigest())
    return path


def test_corrupt_snapshot_never_loaded(sample, monkeypatch):
    sample.write_bytes(b"changed before verification")
    loader = Mock(side_effect=AssertionError)
    monkeypatch.setattr(v.joblib, "load", loader)
    with pytest.raises(ValueError, match="integrity"):
        v._read_model()
    loader.assert_not_called()


def test_replacement_after_authentication(sample, monkeypatch):
    original = v.authenticated

    def replace(path, digest):
        authenticated = original(path, digest)
        path.write_bytes(b"changed after verification")
        return authenticated

    def inspect(stream):
        assert isinstance(stream, BytesIO)
        assert sample.read_bytes() == b"changed after verification"
        return stream.read()

    monkeypatch.setattr(v, "authenticated", replace)
    monkeypatch.setattr(v.joblib, "load", inspect)
    assert v._read_model() == b"authenticated fixture"


def test_evidence_required_before_load(monkeypatch):
    monkeypatch.setattr(v, "_read_model", Mock(side_effect=AssertionError))
    monkeypatch.setattr(v.f, "evidence", Mock(side_effect=ValueError("missing evidence")))
    with pytest.raises(ValueError, match="missing evidence"):
        v.load_candidate()
    v._read_model.assert_not_called()
