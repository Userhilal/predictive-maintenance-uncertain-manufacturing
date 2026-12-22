"""MLflow import on a temporary store. Run with mlops_env/.venv/Scripts/python.exe -m pytest tests/mlops"""
import pytest

pytest.importorskip("mlflow", reason="needs mlops_env: uv sync --locked --project mlops_env --group dev")

from src import registry  # noqa: E402
from src.mlops import history, summary, track  # noqa: E402


@pytest.fixture(scope="module")
def imported(tmp_path_factory):
    storage = tmp_path_factory.mktemp("mlflow")
    first, second = track.import_all(storage), track.import_all(storage)
    return storage, first, second


def test_every_run_names_its_evidence_origin_and_status():
    rows = history.runs()
    assert {row["experiment"] for row in rows} == set(history.EXPERIMENTS)
    for row in rows:
        assert (registry.ROOT / row["evidence"]).is_file() and row["stage"] in history.STAGES and row["reason"] and row["protocol"]
    assert not [row for row in rows if "PRODUCTION" in row["stage"].upper()]
    assert {row["experiment"] for row in rows if row["origin"] == "MEASURED_HERE"} <= {"RAG Evaluation", "Agent Evaluation"}


def test_blocked_scientific_statuses_are_kept():
    stages = {row["model"]["name"]: row["stage"] for row in history.runs() if row["model"]}
    assert stages["ai4i_h1"] == stages["scania_c1"] == stages["scania_survival"] == "RELEASE_BLOCKED"
    assert stages["vision_defects"] == "EXPERIMENTAL"
    pinned = {row["model"]["name"]: row["model"]["sha256"] for row in history.runs() if row["model"]}
    assert all(pinned[name] == row["sha256"] for name, row in registry.models().items())


def test_a_copied_number_must_still_be_in_its_document():
    with pytest.raises(ValueError, match="no longer contains"):
        history.quoted("docs/modeling/evaluation_report.md", macro_f1="0.77")  # Part of 0.773, not a number of its own.


def test_a_second_import_adds_nothing(imported):
    _, first, second = imported
    assert first["added"] == first["runs"] == len(history.runs()) and second["added"] == 0


def test_runs_are_tagged_as_history_and_hold_their_evidence(imported):
    client = track.connect(imported[0])
    experiment = client.get_experiment_by_name("AI4I Binary")
    found = {row.info.run_name: row for row in client.search_runs([experiment.experiment_id])}
    row = found["Random forest, sigmoid calibration (H1)"]
    assert row.data.tags["origin"] == "HISTORICAL_IMPORT" and row.data.tags["trained_by_this_import"] == "false"
    assert row.data.metrics["brier"] == pytest.approx(.016280431626) and len(row.data.tags["evidence_commit"]) in (0, 40)
    assert [item.path for item in client.list_artifacts(row.info.run_id, "evidence")]


def test_registered_models_have_no_weights_and_no_alias(imported):
    client = track.connect(imported[0])
    models = {row.name: row for row in client.search_registered_models()}
    assert set(models) == {*registry.models(), "ai4i_h1"}
    for name, model in models.items():
        assert not model.aliases
        assert all(version.tags["weights"] == "NOT_STORED" and version.tags["production_approved"] == "false"
                   for version in client.search_model_versions(f"name = '{name}'"))


def test_unknown_status_is_refused(imported):
    track.connect(imported[0])
    with pytest.raises(ValueError):
        track.log(history.runs()[0] | {"stage": "PRODUCTION"})


def test_the_application_reads_the_export(imported):
    data = summary.read(imported[0] / "summary.json")
    assert data["status"] == "AVAILABLE" and sum(len(row["runs"]) for row in data["experiments"]) == len(history.runs())
