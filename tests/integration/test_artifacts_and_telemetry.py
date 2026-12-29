"""Transfer of the private packages, server figures and the MLflow summary reader. Packages here are fake."""
import json
from sqlite3 import OperationalError
from zipfile import ZipFile

import pytest

from src import artifacts, registry, telemetry
from src.mlops import summary
from src.rag.ingest import sha256_file
from src.store import Store


@pytest.fixture
def package(tmp_path, monkeypatch):
    """A fake registry with one model, and its files in a transfer folder."""
    folder = tmp_path / "transfer/scania_c1"
    folder.mkdir(parents=True)
    (folder / "model.bin").write_bytes(b"weights")
    (folder / "package.json").write_text(json.dumps({"files": {"model.bin": sha256_file(folder / "model.bin")}}), encoding="utf-8")
    entry = {"path": "data/processed/fake/1", "sha256": sha256_file(folder / "package.json"), "train": "x", "datasets": []}
    monkeypatch.setattr(registry, "models", lambda: {"scania_c1": entry})
    return folder


def test_restore_installs_only_an_authentic_package_and_never_overwrites(package, tmp_path):
    root = tmp_path / "project"
    assert artifacts.restore(package.parent, root) == {"scania_c1": "RESTORED"}
    installed = root / "data/processed/fake/1"
    assert (installed / "model.bin").read_bytes() == b"weights" and [path.name for path in installed.parent.iterdir()] == ["1"]
    (installed / "model.bin").write_bytes(b"local")
    assert artifacts.restore(package.parent, root) == {"scania_c1": "ALREADY_PRESENT"}
    assert (installed / "model.bin").read_bytes() == b"local"


@pytest.mark.parametrize("file", ["model.bin", "package.json"])
def test_a_changed_file_stops_the_restore(package, tmp_path, file):
    (package / file).write_bytes((package / file).read_bytes() + b" ")
    with pytest.raises(ValueError, match="differs"):
        artifacts.restore(package.parent, tmp_path / "project")
    assert not (tmp_path / "project/data/processed/fake/1").exists()


def test_a_check_installs_nothing_and_one_bad_package_stops_the_others(package, tmp_path, monkeypatch):
    root, good = tmp_path / "project", registry.models()["scania_c1"]
    assert artifacts.restore(package.parent, root, install=False) == {"scania_c1": "AUTHENTIC"} and not root.exists()
    bad = package.with_name("vision_defects")
    bad.mkdir()
    (bad / "package.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(registry, "models", lambda: {"scania_c1": good, "vision_defects": good | {"path": "data/processed/fake/2", "sha256": "x" * 64}})
    with pytest.raises(ValueError, match="vision_defects"):
        artifacts.restore(package.parent, root)
    assert not root.exists()  # The authentic one waits too.
    with pytest.raises(ValueError, match="does not exist"):
        artifacts.restore(tmp_path / "nowhere.zip", root)


def test_an_archive_cannot_write_outside_its_folder(package, tmp_path):
    archive = tmp_path / "transfer.zip"
    with ZipFile(archive, "w") as output:
        output.writestr("scania_c1/../../outside.txt", "x")
    with pytest.raises(ValueError, match="Unsafe"):
        artifacts.restore(archive, tmp_path / "project")
    assert not list(tmp_path.rglob("outside.txt"))


def test_an_export_can_be_restored(package, tmp_path, monkeypatch):
    first, second, archive = tmp_path / "first", tmp_path / "second", tmp_path / "packages.zip"
    artifacts.restore(package.parent, first)
    monkeypatch.setattr(artifacts, "ROOT", first)
    assert artifacts.export(archive) == ["scania_c1"]
    assert artifacts.restore(archive, second) == {"scania_c1": "RESTORED"}


@pytest.mark.parametrize("extra", [(), ("data/processed/other/secret.csv", "notes.txt")])
def test_a_plain_zip_of_the_original_folders_is_accepted(package, tmp_path, extra):
    archive = tmp_path / "packages.zip"
    with ZipFile(archive, "w") as output:
        for path in package.iterdir():
            output.write(path, f"data/processed/fake/1/{path.name}")
        for name in extra:
            output.writestr(name, "x")
    root = tmp_path / "project"
    assert artifacts.restore(archive, root) == {"scania_c1": "RESTORED"}
    assert {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()} == {
        "data/processed/fake/1/model.bin", "data/processed/fake/1/package.json"}


def test_a_plain_zip_cannot_write_outside_its_folder(package, tmp_path):
    archive = tmp_path / "packages.zip"
    with ZipFile(archive, "w") as output:
        output.writestr("data/processed/fake/1/../../../outside.txt", "x")
    with pytest.raises(ValueError, match="Unsafe"):
        artifacts.restore(archive, tmp_path / "project")


def test_protected_files_are_listed_without_being_opened(monkeypatch):
    opened = []
    real = artifacts.sha256_file
    monkeypatch.setattr(artifacts, "sha256_file", lambda path: opened.append(str(path)) or real(path))
    monkeypatch.setattr(artifacts, "SOURCES", {})
    rows = {row["name"]: row for row in artifacts.inventory()}
    assert rows["test_labels.csv"]["status"] in ("PRESENT_NOT_OPENED", "ABSENT")
    assert not [path for path in opened if "test_" in path.replace("\\", "/").rsplit("/", 1)[-1]]


# Server figures
def test_requests_are_counted_by_route_and_survive_a_restart(tmp_path):
    store = Store(tmp_path / "t.sqlite3")
    first = telemetry.Telemetry(store)
    for status, milliseconds in ((200, 10), (200, 300), (400, 5), (503, 5), (500, 9000)):
        first.record("/api/status", status, milliseconds)
    first.flush()
    second = telemetry.Telemetry(Store(store.path))
    second.record("/api/status", 200, 20)
    result = second.summary()
    assert (result["requests"], result["refused"], result["errors"]) == (6, 2, 1)
    row, = result["routes"]
    assert row["max_ms"] == 9000 and row["buckets"] == [4, 0, 1, 0, 1]


def test_the_monitored_name_never_holds_the_address():
    from dashboard.server import route

    assert route("/api/fleet/vehicle?id=1234") == "/api/fleet/vehicle"
    assert route("/reports/12") == "/reports" and route("/secret/name") == "inconnue" and route("/") == "interface"


def test_a_busy_database_does_not_lose_request_counters(tmp_path, monkeypatch):
    store = Store(tmp_path / "t.sqlite3")
    meter = telemetry.Telemetry(store)
    save = store.add_requests

    def busy(_):
        raise OperationalError("database is locked")

    monkeypatch.setattr(store, "add_requests", busy)
    meter.record("/api/status", 200, 20)
    assert meter.summary()["pending_requests"] == 1
    meter.record("/api/status", 200, 40)
    monkeypatch.setattr(store, "add_requests", save)
    result = meter.summary()
    assert (result["requests"], result["pending_requests"], result["routes"][0]["mean_ms"]) == (2, 0, 30)


def test_abstention_counts_only_recorded_outcomes():
    assert telemetry.abstention({})["rate"] is None
    counted = telemetry.abstention({"FAILURE_DETECTED": 3, "UNCERTAIN": 1, "OUT_OF_DISTRIBUTION": 1})
    assert (counted["rate"], counted["out_of_distribution"]) == (.4, 1)


def test_the_experiment_summary_says_when_nothing_was_imported(tmp_path):
    assert summary.read(tmp_path / "none.json")["status"] == "NOT_IMPORTED"
