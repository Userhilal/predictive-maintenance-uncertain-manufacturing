"""Tasks C/D. Numerical contracts and read-only candidate integration."""
from types import SimpleNamespace
import sys
import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier

from src.prediction.ai4i import explainability as x
from src.prediction.ai4i.evaluate_uncertainty import protect_files


def test_authorization_and_ignored_outputs():
    from src.prediction.ai4i.evaluate_explanations import run
    import subprocess
    with pytest.raises(PermissionError):
        run()
    for name in ("validation.csv", "selected.csv", "cases.md", "figures/example.png"):
        subprocess.run(["git", "check-ignore", "-q", str(x.cm.OUTPUT_ROOT / "task_cd_check" / name)],
                       cwd=x.PROJECT_ROOT, check=True)


def test_reject_before_loading(monkeypatch):
    monkeypatch.setattr(x, "MANIFEST", "wrong")
    monkeypatch.setattr(x.cm, "reconstruct", lambda *a, **kw: pytest.fail("load"))
    with pytest.raises(ValueError, match="fingerprint"):
        x.inputs()


def test_trusted_binary_is_pinned(monkeypatch):
    monkeypatch.setattr(x, "MODEL", "wrong")
    with pytest.raises(ValueError, match="Untrusted"):
        x.inputs()


def test_class_one_and_tolerance():
    explanation = SimpleNamespace(values=np.zeros((1, 8, 2)), base_values=np.array([[.75, .25]]))
    assert x.positive_shap([0, 1], explanation, [.25])[1:] == (.25, 0.)
    with pytest.raises(ValueError):
        x.positive_shap([1, 0], explanation, [.25])
    with pytest.raises(ValueError, match="additivity"):
        x.positive_shap([0, 1], explanation, [.25 + 2*x.TOL])


@pytest.mark.parametrize("shape", [(1, 7, 2), (1, 8, 1), (1, 8, 2), (2, 8, 2)])
def test_nonfinite_or_invalid_shape(shape):
    exp = SimpleNamespace(values=np.full(shape, np.nan), base_values=np.zeros((1, 2)))
    with pytest.raises(ValueError):
        x.positive_shap([0, 1], exp, [0])


@pytest.fixture(scope="module")
def validation():
    # Run the same protection on the real loader for this fixture only.
    active = [True]
    def guard(event, args):
        if active[0]:
            protect_files(event, args)
    sys.addaudithook(guard)
    try:
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(RandomForestClassifier, "fit", lambda *a, **k: pytest.fail("training"))
            yield x.inputs()
    finally:
        active[0] = False


def test_archived_alignment(validation):
    bundle, X, c, errors = validation
    assert len(c) == c.index.nunique() == 1497
    assert max(errors.values()) <= 1e-12
    assert bundle["status"] == x.cm.STATUS
    assert c.pending_10.sum() == 149
    assert c.loc[c.cell.eq("fn"), "pending_10"].all()
    assert len(X) == len(c)


def test_joint_shuffle(validation):
    _, X, _, _ = validation
    order = np.random.default_rng(42).permutation(len(X))
    shuffled = x.shuffle(X, [0, 1, 2], order)
    np.testing.assert_array_equal(shuffled.iloc[:, :3], X.iloc[order, :3])
    assert shuffled.iloc[:, :3].sum(axis=1).eq(1).all()
    pd.testing.assert_frame_equal(shuffled.iloc[:, 3:], X.iloc[:, 3:])


def test_selection(validation):
    _, _, c, _ = validation
    tags = x.select(c)
    assert list(tags.items()) == list(x.select(c.iloc[::-1]).items())
    for tag in ("fn", "fp", "tp", "tn", "high_sd"):
        assert sum(tag in t for t in tags.values()) == (9 if tag == "fn" else 5)
    assert {i for i in tags if "fp" in tags[i]} == set(c[c.cell == "fp"].nlargest(5, "sigmoid").index)
    tied = c.assign(sigmoid=.5, dispersion=.1)
    assert x.select(tied) == x.select(tied.iloc[::-1])


def test_actual_shap(validation):
    bundle, X, c, _ = validation
    phi, _, err = x.tree_shap(bundle["model"], X.iloc[:3], c.iloc[:3])
    assert phi.shape == (3, 8) and err <= x.TOL


def test_saved_evidence_when_available():
    """Post-run integration check, without refitting or repeating explanations."""
    from src.prediction.ai4i.evaluate_explanations import verify
    import json
    import subprocess
    out = x.cm.OUTPUT_ROOT / "task_cd_20261215T032822751186Z"
    if not out.exists():
        pytest.skip("Owner-local C/D run unavailable")
    assert x.sha256_file(out / "provenance.json") == (
        "d82940eba031da2b92512cd941249a52cedbdf386c06bea2d2318cc1fea9373e")
    meta = json.loads((out / "provenance.json").read_bytes())
    assert meta["candidate"] == x.MODEL and meta["task_b_manifest"] == x.MANIFEST
    for name, digest in meta["output_sha256"].items():
        assert x.sha256_file(out / name) == digest
    assert len(meta["output_sha256"]) == 42
    verify(out)
    cards = (out / "cases.md").read_text(encoding="utf8")
    local = pd.read_csv(out / "selected.csv")
    for uid in local.source_udi:
        assert f"case_{uid}.png" in cards and (out / "figures" / f"case_{uid}.png").is_file()
    assert not subprocess.check_output(["git", "ls-files", str(out)], cwd=x.PROJECT_ROOT)
    repeats = pd.read_csv(out / "permutations.csv")
    result = pd.read_csv(out / "groups.csv", index_col="group")
    for col in ("ap_drop", "brier_rise"):
        by_group = repeats.groupby("group")[col]
        assert by_group.size().eq(30).all()
        np.testing.assert_allclose(by_group.mean(), result.sort_index()[col], atol=1e-12, rtol=0)
        np.testing.assert_allclose(by_group.std(), result.sort_index()[col+"_sd"], atol=1e-12, rtol=0)
