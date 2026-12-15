"""H1 contract and owner-local build. Synthetic software probes only."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock

import numpy as np
import pytest

from src.prediction.ai4i import inference as h, package_inference as build

f = build.f
S = json.loads(f.OFFICIAL.read_bytes())["inputs"]
ROW = dict(product_type="L", air_temperature_K=300, process_temperature_K=310,
           rotational_speed_rpm=1540, torque_Nm=40, tool_wear_min=108)


@pytest.mark.parametrize("t", ["H", "L", "M"])
def test_physical_contract(t):
    X, warnings = h.encode([dict(ROW, product_type=t, udi=123)], S)
    assert tuple(X.columns) == f.x.FEATURE_COLUMNS and warnings == [[]]
    assert X.iloc[0, :3].tolist() == [int(t == k) for k in "HLM"]
    assert X.dtypes.astype(str).tolist() == f.DTYPES
    for field, key in zip(h.FIELDS, f.x.PHYSICAL):
        spec = S["numeric"][key]
        assert X[spec["derived_feature_name"]][0] == (
            ROW[field]-spec["train_only_mean"])/spec["train_only_population_std"]


@pytest.mark.parametrize("change", [
    {"product_type": "l"}, {"product_type": None}, {"Machine failure": 1}, {"UDI": 2},
    {"Product ID": "x"}, {"TWF": 1}, {"udi": True}, {"udi": 0}, {"torque_Nm": "40"},
    {"air_temperature_K": None}, {"process_temperature_K": 0}, {"rotational_speed_rpm": 0},
    {"tool_wear_min": -1e-15}, {"torque_Nm": False}, {"torque_Nm": -2},
    {"torque_Nm": np.nan}, {"tool_wear_min": np.inf}, {"air_temperature_K": 1e300},
])
def test_invalid(change):
    with pytest.raises(ValueError):
        h.encode([ROW, ROW | change], S)


@pytest.mark.parametrize("rows", [[], [None], [{}], ROW, "test.csv"])
def test_missing_or_path(rows):
    with pytest.raises(ValueError):
        h.encode(rows, S)


def test_support_is_a_warning():
    X, flags = h.encode([dict(ROW, tool_wear_min=0, process_temperature_K=350)], S)
    assert len(X) == 1 and flags == [["process_temperature_K", "thermal_gap_K"]]


def test_boundaries():
    d = .15076093003084715
    t = .16
    p = np.array([t-d, t+d, np.nextafter(t, 0.), t, np.nextafter(t+d, 1.), 0., 1.])
    binary, decision = h.decisions(p)
    assert binary.tolist() == [False, True, False, True, True, False, True]
    assert decision.tolist() == ["REVIEW", "REVIEW", "REVIEW", "REVIEW", "ALERT", "NORMAL", "ALERT"]


@pytest.fixture(scope="module")
def bundle():
    if not (f.x.B/"candidate.joblib").exists():
        pytest.skip("Local owner artifacts required")
    files, _ = build.assemble()
    return files, sha256(files["integrity.json"]).hexdigest()


def unpack(files, path):
    for name, data in files.items():
        target = path/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


@pytest.mark.parametrize("file", ["candidate.joblib", h.VERSION+".json", "integrity.json",
                                  "ai4i_inference/inference.py", "extra.py"])
def test_tamper_before_deserialization(file, tmp_path, bundle, monkeypatch):
    files, pin = bundle
    unpack(files, tmp_path)
    (tmp_path/file).write_bytes(b"corrupt")
    load = Mock(side_effect=AssertionError)
    monkeypatch.setattr(h.joblib, "load", load)
    with pytest.raises(ValueError):
        h.Predictor(tmp_path, pin)
    load.assert_not_called()


def test_reuse_and_no_fit(bundle, tmp_path, monkeypatch):
    files, pin = bundle
    unpack(files, tmp_path)
    with pytest.raises(ValueError):
        h.Predictor(tmp_path, "0"*64)
    monkeypatch.setattr(h.RandomForestClassifier, "fit", Mock(side_effect=AssertionError))
    loader = Mock(wraps=h.joblib.load)
    monkeypatch.setattr(h.joblib, "load", loader)
    model = h.Predictor(tmp_path, pin)
    plain = model.predict(ROW)
    assert model._explainer is None and "explanation" not in plain
    assert plain == model.predict_batch([ROW, ROW])[0]
    assert model.predict(dict(ROW, udi=7)) == dict(plain, udi=7)
    explained = model.predict(ROW, explain=True)
    assert explained == model.predict_batch([ROW, ROW], explain=True)[1]
    assert json.loads(json.dumps(explained, allow_nan=False)) == explained
    e = explained.pop("explanation")
    assert explained == plain and len(e["contributions"]) == 8
    assert abs(e["reference"]+sum(e["contributions"].values())-plain["raw_rf_score"]) <= 1e-8
    loader.assert_called_once()


def test_relocated_cli_without_datasets(bundle, tmp_path):
    files, pin = bundle
    root = tmp_path/"other path"/"component"
    unpack(files, root)
    assert all(Path(k).suffix not in {".csv", ".parquet"} for k in files)
    script = """
import os, sys, runpy
def guard(event, args):
    if event == 'open' and str(args[0]).lower().endswith('.csv'):
        raise AssertionError
    if event == 'import' and args[0].split('.')[0] in {'shap', 'matplotlib'}:
        raise AssertionError
sys.addaudithook(guard)
sys.path.insert(0, os.getcwd())
runpy.run_module('ai4i_inference', run_name='__main__')
"""
    data = subprocess.check_output([sys.executable, "-I", "-B", "-c", script, "--sha256", pin,
                                    "L", "300", "310", "1540", "40", "108"], cwd=root)
    assert json.loads(data)["status"] == h.STATUS


def test_locked_and_private():
    assert not build.g.RELEASES
    with pytest.raises(PermissionError):
        build.g.protect_files("open", ("test.csv",))
    subprocess.run(["git", "check-ignore", "-q", "reports/ai4i/step513_local/h1_mock/model.zip"],
                   cwd=f.ROOT, check=True)


def test_locked_dependency_closure():
    import tomllib
    packages = tomllib.loads((f.ROOT/"uv.lock").read_text(encoding="utf8"))["package"]
    versions = json.loads(f.OFFICIAL.read_bytes())["environment"]["installed"]
    assert "shap" not in h.CORE and "cloudpickle" in h.CORE
    for names in (h.CORE, h.CORE+h.EXTRA):
        for item in packages:
            if item["name"] in names and item["version"] == versions[item["name"]]:
                assert all(dep["name"] in names for dep in item.get("dependencies", []))
