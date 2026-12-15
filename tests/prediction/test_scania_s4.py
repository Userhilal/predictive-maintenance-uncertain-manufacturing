"""S4 public software controls. No private files or fitted estimators."""
from contextlib import ExitStack
import hashlib
import os

import numpy as np
import pytest

from src.prediction.scania import loader as l
from src.prediction.scania.metrics import metrics

SCHEMA = [f"{i}_0" for i in range(105)]


def fixture():
    key = ["fixture", "0.2", "2", "1"]
    return [
        [["vehicle_id", "time_step", *SCHEMA], [*key[:2], "", *(["5"] * 104)]],
        [list(l.s3.index.INDEX_COLUMNS), [*key, "", "", "104", "1"]],
        [list(l.s3.manifest.FIELDS),
         [*key, l.s3.manifest.vehicle_partition("fixture"), l.s3.manifest.STATUSES[2], ""]],
    ]


def align(data):
    return list(l.aligned(*(iter(x) for x in data), SCHEMA))


def test_missing_unknown():
    row = align(fixture())[0]
    assert row[2] == "" and np.isnan(row[3][0]) and row[4] == 1
    l.check_values(np.array(row[3]), row[4])
    assert row[1] == align(fixture())[0][1]


@pytest.mark.parametrize("col", range(7))
def test_alignment(col):
    data = fixture()
    data[2][1][col] = "0"
    with pytest.raises(ValueError):
        align(data)


def test_duplicates_and_lost():
    data = fixture()
    for stream in data:
        stream.append(stream[1])
    with pytest.raises(ValueError, match="unordered"):
        align(data)
    data[1].pop()
    with pytest.raises(ValueError, match="Missing"):
        align(data)


@pytest.mark.parametrize("bad", ["vehicle_id", "time_step", "future", "Spec_0",
                                 "target", "time_to_event", "partition", "UNKNOWN", "1_0"])
def test_forbidden(bad):
    data = fixture()
    data[0][0][2] = bad
    with pytest.raises(ValueError):
        align(data)


@pytest.mark.parametrize("bad", ["nan", "-Inf", "Inf", "1e999"])
def test_nonfinite(bad):
    data = fixture()
    data[0][1][-1] = bad
    _, _, _, values, missing = align(data)[0]
    with pytest.raises(ValueError):
        l.check_values(np.array(values), missing)


def test_weighting_and_groups():
    w, error = l.weights(["a", "a", "b"])
    np.testing.assert_array_equal(w, [.5, .5, 1])
    assert error == 0
    with pytest.raises(ValueError):
        l.s3.disjoint({"a"}, {"a"})


def test_weighted_metrics():
    y = np.array([0, 0, 1])
    p = np.array([.1, .1, .1])
    a = metrics(y, p, np.array([.5, .5, 1]))
    assert a["AP"] == .5 and a["AUC"] == .5
    assert metrics(y, p)["AP"] == pytest.approx(1/3)
    assert a["confusion"] == [[1, 0], [1, 0]]
    assert a["MCC"] is a["Precision"] is None
    assert a["Recall"] == a["F1"] == a["F2"] == 0
    b = metrics(y, np.array([.1, .4, .5]))
    assert b["MCC"] == b["AP"] == b["F2"] == 1


@pytest.mark.parametrize("p", ["test_labels.csv", "validation_labels.csv",
    "validation_operational_readouts.csv", "validation_specifications.csv",
    "train_tte.csv", "train_specifications.csv", "../scania/train_operational_readouts.csv"])
def test_refuse(p, tmp_path):
    path = l.RAW.parent / p
    with pytest.raises(PermissionError):
        l.guard(tmp_path)("open", (path, "r", os.O_RDONLY))
    with pytest.raises(PermissionError), ExitStack() as stack:
        l.checked(stack, path, "")


def test_private_derivatives_and_write_denied(tmp_path):
    for p in [l.RUN / "validation_observed_index.csv", l.DATA / "processed/test.csv",
              l.DATA / "processed/ai4i_test_features.csv", l.ROOT / "reports/hidden.json"]:
        with pytest.raises(PermissionError):
            l.guard(tmp_path)("open", (p, "r", os.O_RDONLY))
    with pytest.raises(PermissionError):
        l.guard(tmp_path)("open", (l.RAW, "w", os.O_WRONLY))


def test_authenticated_handle(tmp_path, monkeypatch):
    p = tmp_path / "example.json"
    p.write_bytes(b"{}")
    monkeypatch.setattr(l.s3, "ROOT", tmp_path)
    monkeypatch.setattr(l, "ALLOWED", (p,))
    with ExitStack() as stack:
        assert l.checked(stack, p, hashlib.sha256(b"{}").hexdigest()).read() == b"{}"
        with pytest.raises(ValueError):
            l.checked(stack, p, "0" * 64)


def test_prediction_artifacts_closed(tmp_path, monkeypatch):
    from src.prediction.scania import report
    monkeypatch.setattr(l.s3, "ROOT", tmp_path)
    path = tmp_path / "training_manifest.json"
    path.write_bytes(b"{}")
    with pytest.raises(ValueError, match="Training manifest"):
        report.authenticate(tmp_path, "0" * 64)
    path.write_text('{"utc":"' + tmp_path.name + '","outputs":{"../test.csv":"x"}}')
    with pytest.raises(ValueError, match="Run scope"):
        report.authenticate(tmp_path, report.HASH(path))


def test_report_refuses_invalid_predictions():
    y = np.array([0, 1])
    for p in [np.array([0., np.nan]), np.array([-.1, .3]), np.array([.1])]:
        with pytest.raises(ValueError):
            metrics(y, p)
    with pytest.raises(ValueError):
        metrics(y, np.array([0., .5]), np.array([1., 0.]))


def test_valid_known_row_and_schema_order():
    data = fixture()
    data[2][1][-2:] = [l.s3.manifest.STATUSES[0], "1"]
    assert align(data)[0][2] == "1"
    data[0][0][2:] = reversed(SCHEMA)
    with pytest.raises(ValueError, match="allowlist"):
        align(data)
