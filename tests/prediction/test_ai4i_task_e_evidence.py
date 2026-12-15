"""Post-run consistency tests without repeating the experiment."""
import json
import subprocess
import pandas as pd
import pytest

from src.prediction.ai4i.evaluate_robustness import validate, sha256_file, PROJECT_ROOT
from src.prediction.ai4i.robustness import x, DIGEST, BOUNDARY, THRESHOLD

OUT = x.cm.OUTPUT_ROOT / "task_e_20261215T034359901551Z"


@pytest.fixture(scope="module")
def evidence():
    if not OUT.exists():
        pytest.skip("Local E evidence unavailable")
    manifest = OUT / "provenance.json"
    assert sha256_file(manifest) == "1962cd28da226caff5054baea6ed224a173ae043a6d881a05dd9b4b3665aa9de"
    m = json.loads(manifest.read_bytes())
    assert m["task_cd"] == DIGEST and m["candidate"] == x.MODEL
    for name, digest in m["output_sha256"].items():
        assert sha256_file(OUT / name) == digest
    return m


def test_verified_local_run(evidence):
    assert len(evidence["output_sha256"]) == 15
    validate(OUT)
    assert not subprocess.check_output(["git", "ls-files", str(OUT)], cwd=PROJECT_ROOT)


def test_pair_accounting(evidence):
    p = pd.read_csv(OUT / "paired.csv", converters={"sigmoid": float})
    invalid = pd.read_csv(OUT / "exclusions.csv")
    combined = pd.concat([p, invalid])
    assert combined.groupby("scenario").source_udi.nunique().eq(1497).all()
    assert invalid.reason.eq("negative_wear").all()
    assert p.batch.eq(p.rank_distance <= 149).all()
    assert p.fixed.eq((p.sigmoid-THRESHOLD).abs() <= BOUNDARY).all()
    s = pd.read_csv(OUT / "scenarios.csv", index_col="scenario")
    for name, rows in p.groupby("scenario"):
        assert rows.alert.ne(rows.base_sigmoid >= THRESHOLD).sum() == s.loc[name, "flips"]
        assert abs((rows.sigmoid-rows.base_sigmoid).abs().mean()-s.loc[name, "sigmoid_mean"]) < 1e-12


def test_selected_coverage(evidence):
    h = pd.read_csv(OUT / "shap.csv")
    assert len(h) == 391 and h.scenario.nunique() == 14
    assert h.source_udi.nunique() == 28
    assert h.initial_fn.sum() == 9*14 and h.top_fp.sum() == 5*14
    assert h.max_error.max() <= x.TOL
    assert (h.l1-h.filter(regex="^absolute_").sum(axis=1)).abs().max() < 1e-12
