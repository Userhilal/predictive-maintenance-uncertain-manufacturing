"""Read-only Task E tests. No refitting or access to protected observations."""
import sys
import numpy as np
import pytest
from sklearn.ensemble import RandomForestClassifier
from src.prediction.ai4i import robustness as r
from src.prediction.ai4i.evaluate_uncertainty import protect_files


@pytest.fixture(scope="module")
def data():
    active = [True]

    def guard(event, args):
        if active[0]:
            protect_files(event, args)

    sys.addaudithook(guard)
    try:
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(RandomForestClassifier, "fit", lambda *a, **kw: pytest.fail("fit"))
            yield r.inputs()
    finally:
        active[0] = False


def test_digest_before_load(monkeypatch):
    monkeypatch.setattr(r, "DIGEST", "wrong")
    monkeypatch.setattr(r.x, "inputs", lambda: pytest.fail("premature load"))
    with pytest.raises(ValueError, match="provenance"):
        r.inputs()


def test_zero(data):
    bundle, X, c, _, _, spec, _ = data
    Z, _, excluded = r.transform(X, r.perturb(c, "Zero", 0, 0), spec)
    assert excluded.empty and tuple(Z.columns) == r.x.FEATURE_COLUMNS
    np.testing.assert_allclose(X, Z, rtol=0, atol=1e-10)
    p = r.predict(bundle, Z)
    for name in p:
        r.x.cm.compare(p[name], c[name])
    result, reviews = r.compare(c, p, set(c.index[c.pending_10]))
    assert result["flips"] == result["delta_f2"] == 0
    assert all(v["pending"] == 149 and v["jaccard"] == 1 for v in reviews)


def test_physical(data):
    _, X, c, _, _, spec, _ = data
    a = c[r.x.PHYSICAL].values
    assert len(set(r.scenarios())) == 43
    for family, level, sign in r.scenarios():
        p = r.perturb(c, family, level, sign)
        np.testing.assert_array_equal(p, r.perturb(c.iloc[::-1], family, level, sign)[::-1])
        Z, _, bad = r.transform(X, p, spec)
        assert len(Z)+len(bad) == len(X)
        assert Z.iloc[:, :3].equals(X.loc[Z.index].iloc[:, :3])
        if family == "Wear":
            np.testing.assert_array_equal(p[:, 4], a[:, 4]+sign*[1, 5, 10][level-1])
            assert len(bad) == (p[:, 4] < 0).sum()
        if family == "Speed":
            np.testing.assert_array_equal(p[:, 2], np.round(a[:, 2]*(1+sign*[.01,.02,.05][level-1])))
        if family == "Common":
            np.testing.assert_allclose(p[:, 1]-p[:, 0], a[:, 1]-a[:, 0])
        if family == "Reciprocal":
            assert np.all(abs(p[:, 2]*p[:, 3] - a[:, 2]*a[:, 3]) <= .051*p[:, 2]+.51*p[:, 3])


def test_invalid(data):
    _, X, c, _, _, spec, _ = data
    a = r.perturb(c, "Zero", 0, 0)
    bad = X.copy()
    bad.iloc[0, :3] = 0
    with pytest.raises(ValueError):
        r.transform(bad, a, spec)
    a[0, 0] = np.inf
    with pytest.raises(ValueError):
        r.transform(X, a, spec)
    with pytest.raises(ValueError):
        r.aligned(c.iloc[1:], c)
    with pytest.raises(ValueError):
        r.aligned(c.assign(actual_failure=1-c.actual_failure), c)


def test_changes():
    a, b = np.array([.15, .16, .17]), np.array([.16, .14, .17])
    assert r.changes(a, b) == dict(up=1, down=1, flips=2, rate=2/3)
    assert r.overlap({1, 2}, {2, 3}) == dict(intersection=1, union=3, entered=1, exited=1, jaccard=1/3)
    assert r.metrics(np.zeros(3), np.zeros(3))["precision"] is None


def test_attributions():
    a = np.array([[.1, -.2, 1e-6, 0, 0, 0, 0, 0]])
    b = -a
    d = r.shap_diff(a, b)
    assert d["reversals"][0] == 2 and d["near_reversals"][0] == 1
    assert d["dominant"][0] and d["exact"][0] and d["same_set"][0]
    assert d["l1"][0] == pytest.approx(.600002)
    with pytest.raises(ValueError):
        r.shap_diff(a, b[:, :-1])


def test_positive_shap_guard():
    from types import SimpleNamespace
    obj = SimpleNamespace(values=np.zeros((2, 8, 2)), base_values=np.full((2, 2), .5))
    with pytest.raises(ValueError, match="additivity"):
        r.x.positive_shap([0, 1], obj, [.5, .51])


def test_run_guard_and_git():
    from src.prediction.ai4i.evaluate_robustness import run
    import subprocess
    with pytest.raises(PermissionError):
        run()
    subprocess.run(["git", "check-ignore", "-q", "reports/ai4i/step513_local/task_e_check/paired.csv"],
                   check=True, cwd=r.x.PROJECT_ROOT)
