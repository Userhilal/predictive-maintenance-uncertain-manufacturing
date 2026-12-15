"""Public S3 software checks. No project data or model required."""
import csv
import hashlib
import json
import os
from decimal import Decimal
from pathlib import Path
import subprocess
import sys

import pytest

MODULES = Path(__file__).resolve().parents[2] / "src/preprocessing"
sys.path.insert(0, str(MODULES))
try:
    import scania_s3 as s
    import verify_scania_s3 as verification
finally:
    sys.path.pop(0)


@pytest.mark.parametrize("name", [
    "test_labels.csv", "test_specifications.csv", "test_operational_readouts.csv",
    "../scania/train_tte.csv", "train_tte.csv:stream", "train_tte.csv ",
    "test_observed_index.csv", "scania_official_test_vehicle_targets.csv",
    "../ai4i2020.csv", "ai4i_test_features.csv", "Test.csv", "/train_tte.csv",
])
def test_allowlist(name):
    with pytest.raises(PermissionError):
        s.source(name)


def test_guard_before_open(tmp_path):
    # A dedicated process keeps the real audit hook out of the pytest interpreter.
    code = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import scania_s3 as s
s.ROOT = Path.cwd()
s.DATA = s.ROOT / 'data'
s.RAW = s.DATA / 'raw/scania'
s.RAW.mkdir(parents=True)
ok = s.source('train_tte.csv')
ok.write_bytes(b'fixture')
out = s.DATA / 'processed/run'
out.mkdir(parents=True)
sys.addaudithook(s.guard(out))
assert ok.read_bytes() == b'fixture'
for path, mode in [
    (s.RAW / 'test_labels.csv', 'rb'), (ok, 'wb'),
    (out / '../run/train_tte.csv', 'rb'),
    (s.DATA / 'processed/ai4i_test_features.csv', 'rb'),
    (s.DATA / 'processed/scania_official_test_vehicle_targets.csv', 'rb'),
    (s.ROOT / 'reports/protected.json', 'rb'),
    (s.ROOT / 'indirect.csv', 'rb')]:
    try:
        path.open(mode)
    except PermissionError:
        continue
    raise AssertionError(path)
"""
    subprocess.run([sys.executable, "-I", "-B", "-c", code, str(MODULES)],
                   cwd=tmp_path, check=True)


def test_hardlink_substitution(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "ROOT", tmp_path)
    hidden = tmp_path / "protected.csv"
    hidden.write_bytes(b"fixture")
    alias = tmp_path / "train_tte.csv"
    os.link(hidden, alias)
    with pytest.raises(PermissionError):
        s.regular(alias)


def test_authenticated_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "ROOT", tmp_path)
    monkeypatch.setattr(s, "RAW", tmp_path)
    inv = tmp_path / "inventory.json"
    monkeypatch.setattr(s, "INV", inv)
    h = hashlib.sha256(b"fixture").hexdigest()
    members = []
    for n in s.NAMES:
        s.source(n).write_bytes(b"fixture")
        members.append(dict(relative=n, sha256=h, size=7))
    inv.write_text(json.dumps(dict(scania=dict(members=members))))
    monkeypatch.setattr(s, "PINS", {inv: s.index.sha256_file(inv)})
    monkeypatch.setattr(s.index, "validate_audit",
                        lambda _: {"checksums": {n: {"sha256": h} for n in s.NAMES}})
    assert len(s.authenticate()[1]) == 6
    s.source("validation_labels.csv").write_bytes(b"changed")
    with pytest.raises(ValueError, match="validation_labels"):
        s.authenticate()
    inv.write_bytes(b"{}")
    with pytest.raises(ValueError, match="Evidence"):
        s.authenticate()


@pytest.mark.parametrize("t,positive,censored", [
    ("0.2", "1", ""), ("6", "1", ""), ("12", "1", ""), ("24", "1", ""),
    ("47.99999999999999999", "1", ""), ("48", "1", "0"),
    ("48.00000000000000001", "0", "0"),
])
def test_binary_only(t, positive, censored):
    assert s.outcome(Decimal(t), 1) == positive
    assert s.outcome(Decimal(t), 0) == censored


@pytest.mark.parametrize("delay", ["0", "-0.2", "Infinity", "NaN"])
def test_invalid_time(delay):
    for event in [0, 1]:
        with pytest.raises(ValueError):
            s.outcome(Decimal(delay), event)


def test_vehicle_contract():
    groups = set()
    for i in range(40):
        vehicle = f"fixture-{i}"
        digest = hashlib.sha256(("scania-v2-vehicle-internal-split-v1|" + vehicle).encode())
        expected = "train_fit" if int(digest.hexdigest()[:16], 16) % 5 else "internal_holdout"
        assert s.manifest.vehicle_partition(vehicle) == expected
        groups.add(expected)
    assert groups == set(s.EXPECTED)
    s.disjoint({"a"}, {"b"})
    with pytest.raises(ValueError):
        s.disjoint({"a"}, {"a"})


def test_index_reproduction_and_contract(tmp_path):
    schema = [f"x{i}" for i in range(105)]
    src = tmp_path / "sample.csv"
    expected = dict(readouts=2, vehicles=1, feature_missing_counts={"x0": 2})
    def generate(t):
        with src.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["vehicle_id", "time_step", *schema])
            for time in ["0.2", t]:
                writer.writerow(["fixture", time, "", *(["1"] * 104)])
    generate("0.8")
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    for p in [a, b]:
        report, names = s.index.index_observed_rows(src, p, expected, None)
        s.validate_schema(names, schema)
        assert report["source_missing_sensor_cells"] == 2
    assert a.read_bytes() == b.read_bytes()
    with a.open() as stream:
        assert list(csv.DictReader(stream))[1]["gap_since_previous_time_step"] == "0.6"
    for t in ["0.2", "0.1"]:
        generate(t)
        with pytest.raises(ValueError, match="Non-increasing"):
            s.index.index_observed_rows(src, a, expected, schema)
    for forbidden in [*s.contract.FORBIDDEN, "future_count", "time_remaining", "Spec_0"]:
        with pytest.raises(ValueError):
            s.validate_schema([forbidden, *schema[1:]], schema)
    with pytest.raises(ValueError):
        s.validate_schema(schema[::-1], schema)


def test_missing_preserved_and_exclusive_report(tmp_path):
    stat = s.stats.RunningStats()
    for item in ["", "2", "4"]:
        stat.observe(item, "fixture")
    assert stat.result()["original_missing_values"] == 1
    assert stat.result()["mean_of_observed_train_fit_values"] == 3
    with pytest.raises(ValueError):
        stat.observe("inf", "fixture")
    path = s.save(tmp_path / "report.json", {"ok": True})
    with pytest.raises(FileExistsError):
        s.save(path, {})


def test_output_authentication(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "ROOT", tmp_path)
    folder = tmp_path / "fixture"
    (folder / "training").mkdir(parents=True)
    outputs = {}
    for name in verification.OUTPUTS:
        p = folder / name
        p.write_bytes(b"fixture")
        outputs[name] = dict(bytes=7, sha256=s.index.sha256_file(p))
    path = s.save(folder / "recovery_manifest.json",
                  dict(utc=folder.name, version="scania-s3-v1", outputs=outputs))
    digest = s.index.sha256_file(path)
    assert verification.check_files(folder, digest)["outputs"] == outputs
    with pytest.raises(ValueError, match="manifest hash"):
        verification.check_files(folder, "0" * 64)
    (folder / "training/manifest_report.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="manifest_report"):
        verification.check_files(folder, digest)
    (folder / "test_observed_index.csv").write_bytes(b"fixture")
    with pytest.raises(ValueError, match="Unexpected run"):
        verification.check_files(folder, digest)


def test_unknown_cannot_become_negative(tmp_path, monkeypatch):
    monkeypatch.setattr(s.cut, "load_original_endpoints",
                        lambda *_: {"fixture": (Decimal("12"), 0)})
    path = tmp_path / "train_original_observation_manifest.csv"
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(s.manifest.FIELDS)
        writer.writerow(["fixture", "6", 2, 1, s.manifest.vehicle_partition("fixture"),
                         s.manifest.STATUSES[2], "0"])
    with pytest.raises(ValueError, match="Target"):
        s.verify_rows(tmp_path)
