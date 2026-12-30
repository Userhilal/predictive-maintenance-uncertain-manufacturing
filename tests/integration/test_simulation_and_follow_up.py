"""What-if simulation, contributions, follow-up of the readings, declared resources, backup and request limit.

Hand-written records are software fixtures. The registered model is used only when it is installed.
"""
import json
import math
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile

import numpy as np
import pytest

from dashboard import server as dashboard_server
from dashboard.platform_api import Platform
from src import backup, monitoring, registry, reports
from src.decision_support import planning
from src.manufacturing import ai4i_data as data
from src.manufacturing.predict import FULL, ModePredictor, _positive
from src.store import Conflict, PlanConflict, Store

from test_planning import APPROVER, DAY, MODEL, OPERATOR, PASSWORD, approve, diagnosis, plan, platform, submit  # noqa: F401
from test_platform import RECORD, call, server, sign_in, store  # noqa: F401

FIELDS = dict(zip(data.FIELDS, (298.0, 308.0, 1500.0, 40.0, 100.0), strict=True))


class Formula(ModePredictor):
    """A hand-written score with an interaction, to check the shares by calculation."""

    def __init__(self):
        self.support = {"median": {field: 0.0 for field in data.FIELDS}, "minimum": {field: -9 for field in data.FIELDS}, "maximum": {field: 9 for field in data.FIELDS}}


def test_contributions_share_the_score_exactly_and_split_an_interaction():
    model, values = Formula(), np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    rows = model._coalitions(values)
    assert rows[FULL].tolist() == values.tolist() and rows[0].tolist() == [0] * 5
    scores = rows[:, 0] + rows[:, 3] * rows[:, 4]  # Torque and wear act only together. Two readings are unused.
    shares = {row["factor"]: row["contribution"] for row in model._contributions(values, scores)}
    assert sorted(shares.values()) == pytest.approx([0, 0, 1, 10, 10]) and sum(shares.values()) == pytest.approx(scores[FULL] - scores[0])


installed = pytest.mark.skipif(not registry.entry("ai4i_modes")[0].exists(), reason="ai4i_modes is not installed locally")


@pytest.fixture(scope="module")
def model():
    return ModePredictor(*registry.entry("ai4i_modes"))


@installed
def test_the_simulation_gives_the_same_scores_as_two_predictions(model):
    after = RECORD | {"torque_Nm": 60.0, "tool_wear_min": 200.0}
    result = model.simulate(RECORD, after, "torque_Nm")
    assert result["before"] == model.predict(RECORD) and result["after"] == model.predict(after)
    curve = result["curve"]
    assert len(curve["x"]) == 41 and curve["value"] == 60.0 and any(value is None for value in curve["scores"]["OSF"])
    i = next(i for i, value in enumerate(curve["scores"]["OSF"]) if value is not None)
    point = next(row for row in model.predict(after | {"torque_Nm": curve["x"][i]})["modes"] if row["mode"] == "OSF")
    assert curve["scores"]["OSF"][i] == pytest.approx(point["score"]) and "pas une preuve" in result["limit"]
    outside = model.simulate(RECORD, RECORD | {"torque_Nm": 500.0})
    assert outside["after"]["status"] == "OUT_OF_DISTRIBUTION" and outside["curve"] is None
    assert all(row["contributions"] == [] for row in outside["after"]["modes"] if "contributions" in row)
    for wrong in ({"product_type": "M"}, {"torque_Nm": None}):
        with pytest.raises(ValueError):
            model.simulate(RECORD, RECORD | wrong)
    with pytest.raises(ValueError):
        model.simulate(RECORD, RECORD, "product_type")


@installed
def test_reading_the_trees_directly_changes_no_bit_of_the_scores(model):
    values = np.random.default_rng(7).uniform((296, 306, 1200, 10, 0), (304, 313, 2800, 75, 250), (60, 5))
    kinds = np.array(["L", "M", "H"] * 20)
    x = data.features(kinds, values, physical=model.package["physical_features"])
    for members in model.members.values():
        for member in members:
            assert np.array_equal(_positive(member, x), member.predict_proba(x)[:, 1])


@installed
def test_a_simulation_over_http_records_nothing_and_the_report_shows_the_contributions(model, store):  # noqa: F811
    platform = Platform(store, modes=model)  # noqa: F811
    saved = platform.predict(RECORD | {"torque_Nm": 66.0, "tool_wear_min": 200.0}, "omar", OPERATOR)
    before = store.audit()["events"]
    assert platform.modes.simulate(RECORD, RECORD)["after"]["status"] and store.audit()["events"] == before
    titles = {section["title"]: section for section in reports.manufacturing(saved)["sections"]}
    shown = titles["Mesures qui ont le plus pesé"]
    assert saved["prediction"]["detected"] and len(shown["rows"]) == 5 * len(saved["prediction"]["detected"] + saved["prediction"]["uncertain"])


def test_the_committed_importance_and_reference_describe_the_served_model():
    digest = registry.entry("ai4i_modes")[1]
    importance = json.loads((registry.ROOT / "docs/modeling/ai4i_importance.json").read_text(encoding="utf-8"))
    reference = json.loads(monitoring.REFERENCE.read_text(encoding="utf-8"))
    assert importance["served_package_sha256"] == reference["served_package_sha256"] == digest
    assert importance["partition"] == "validation" and reference["partition"] == "training"
    assert all(sum(row["share"]) == pytest.approx(1, abs=1e-4) and len(row["share"]) == len(row["edges"]) + 1 for row in reference["fields"].values())


def test_no_new_file_enters_the_frozen_configuration_of_the_historical_model():
    """The frozen H1 code pins every configs/ai4i_*.json by SHA-256. One more file there makes it refuse its own model."""
    assert sorted(path.name for path in (registry.ROOT / "configs").glob("ai4i_*.json")) == [
        "ai4i_baseline_models.json", "ai4i_evaluation_protocol.json", "ai4i_imbalance_strategy.json", "ai4i_test_access_policy.json"]


# Follow-up
def saved_row(record, status="NO_FAILURE_DETECTED", score=.1, mode_status="NOT_DETECTED"):
    return {"record": record, "prediction": {"status": status, "modes": [{"mode": "OSF", "score": score, "threshold": .5, "status": mode_status}]}}


def test_no_drift_is_given_for_a_few_demonstrations(tmp_path):
    assert monitoring.summary([])["quality"]["diagnoses"] == 0 and monitoring.summary([])["drift"]["status"] == "NOT_ENOUGH_DATA"
    record = {"product_type": "L", **FIELDS}
    rows = [saved_row(record)] * 300 + [saved_row(record | {"torque_Nm": None})]
    found = monitoring.summary(rows)
    assert found["quality"] | {"missing": None} == {"diagnoses": 301, "distinct": 2, "repeated": 299, "complete": 1, "outside_domain": 0, "missing": None}
    assert found["drift"]["status"] == "NOT_ENOUGH_DATA" and found["drift"]["fields"] == [] and found["quality"]["missing"]["Couple"] == 1
    assert found["scores"] == {"OSF": {"counts": [0, 1, *[0] * 8], "threshold": .5}}  # A repeated record counts once.
    assert monitoring.summary(rows, "another package")["drift"]["status"] == "NO_REFERENCE"
    assert found["performance"]["status"] == "NO_CONFIRMED_FAILURE"


def test_monitoring_deduplicates_after_selecting_the_served_model():
    row = saved_row({"product_type": "L", **FIELDS})
    digest = registry.entry("ai4i_modes")[1]
    current = row | {"prediction": row["prediction"] | {"package_sha256": digest}}
    result = monitoring.summary([current, row], digest)
    assert result["quality"]["distinct"] == 1
    assert result["scores"]["OSF"]["counts"][1] == 1
    assert result["score_scope"]["excluded_diagnoses"] == 1


def test_drift_compares_the_recorded_values_with_the_training_tenths(tmp_path):
    edges = list(range(1, 10))
    path = tmp_path / "reference.json"
    path.write_text(json.dumps({"served_package_sha256": "x", "fields": {field: {"edges": edges, "share": [.1] * 10} for field in data.FIELDS}}))
    same = [saved_row({"product_type": "L", **{field: i % 10 + .5 + i / 1e4 for field in data.FIELDS}}) for i in range(100)]
    fields = monitoring.summary(same, "x", path)["drift"]["fields"]
    assert {row["level"] for row in fields} == {"STABLE"} and fields[0]["index"] == 0
    moved = [saved_row({"product_type": "L", **{field: 9.5 + i / 1e4 for field in data.FIELDS}}) for i in range(100)]
    assert {row["level"] for row in monitoring.summary(moved, "x", path)["drift"]["fields"]} == {"SHIFTED"}
    assert monitoring.stability([.5, .5], [75, 25]) == pytest.approx(.25 * math.log(1.5) - .25 * math.log(.5))


# Resources
def test_a_declared_quantity_allows_as_many_interventions_at_the_same_time():
    items = [(name, plan()) for name in "abc"]
    assert set(planning.conflicts(items[:2])) == {"a", "b"}  # A name that nobody declared counts for one unit.
    two = {"équipe a": ("PERSON", 2)}
    assert planning.conflicts(items[:2], two) == {} and set(planning.conflicts(items, two)) == {"a", "b", "c"}
    part = {"équipe a": ("PART", 2)}
    assert planning.conflicts(items, part) == {} and planning.shortages(items[:2], part) == {}
    assert planning.shortages(items, part) == {name: ["équipe a"] for name in "abc"}


def test_resources_are_versioned_traced_and_checked_when_planning(platform):  # noqa: F811
    saved = platform.store.save_resource("Roulement 6205", "PART", 1, None, 0, OPERATOR)
    assert saved[0] | {"updated": None} == {"id": 1, "name": "Roulement 6205", "kind": "PART", "quantity": 1, "note": None, "version": 1,
                                            "updated": None, "updated_by": "omar", "needed_by": [], "left": 1}
    for wrong in (("ROULEMENT 6205", "PART", 3, None, 0), ("Inconnu", "PART", 3, None, 2)):
        with pytest.raises(Conflict):
            platform.store.save_resource(*wrong, OPERATOR)
    for wrong in (("x", "SUPPLIER", 1), ("x", "PART", -1), ("x", "PART", 1.5), ("x", "PART", True), ("  ", "PART", 1)):
        with pytest.raises(ValueError):
            platform.store.save_resource(*wrong, None, 0, OPERATOR)
    with pytest.raises(PermissionError):
        platform.store.save_resource("x", "PART", 1, None, 0, None)
    first, second = (approve(platform, submit(platform, diagnosis(platform), start=f"{DAY}T{hour}:00", resources=["Équipe A"])) for hour in ("08", "14"))
    needs = plan(resources=["roulement 6205"])
    platform.store.plan(first, 1, needs, OPERATOR)
    assert platform.store.resources()[0]["left"] == 0
    later = plan(start=f"{DAY}T14:00", resources=["Roulement 6205"])
    with pytest.raises(PlanConflict, match="Stock"):
        platform.store.plan(second, 1, later, OPERATOR)
    platform.store.plan(second, 1, later, OPERATOR, accept_conflicts=True)
    assert all(row["shortages"] == ["roulement 6205"] for row in platform.store.decision_center())
    assert platform.store.resources()[0]["left"] == -1
    platform.store.save_resource("Roulement 6205", "PART", 2, "Magasin", 1, OPERATOR)
    assert all(row["shortages"] == [] for row in platform.store.decision_center())
    assert sum(row["action"] == "RESOURCE_SAVED" for row in platform.store.audit()["latest"]) == 2


def test_a_new_conflict_is_told_even_when_the_two_plans_already_share_something(platform):  # noqa: F811
    first, second = (approve(platform, submit(platform, diagnosis(platform), resources=["Grue"], assignee=who)) for who in (None, "Karim"))
    platform.store.plan(first, 1, plan(resources=["GRUE"], hours=5), OPERATOR)  # The crane was already shared.
    with pytest.raises(PlanConflict, match=f"Karim .ordre de travail nº {second}") as refused:
        platform.store.plan(first, 2, plan(resources=["Grue"], assignee="Karim"), OPERATOR)
    assert "Grue" not in str(refused.value)
    platform.store.plan(first, 2, plan(resources=["Grue"], assignee="Karim"), OPERATOR, accept_conflicts=True)


def test_a_visitor_reads_no_name_in_the_resources_and_the_conflicts(platform):  # noqa: F811
    for _ in range(2):
        submit(platform, diagnosis(platform), resources=["Nadia"], assignee="Karim")
    rows = platform.store.decision_center()
    assert rows[0]["conflicts"][0]["resources"] == ["Karim", "Nadia"]
    shown = json.dumps(reports.masked(rows), ensure_ascii=False)
    assert "Karim" not in shown and "Nadia" not in shown and "Tour 1" in shown
    saved = {"sections": [{"title": "Proposition", "rows": [["Ressources", "Nadia, Grue"], ["Responsable", "Karim"], ["Priorité", "Normale"]]}]}
    assert reports.readable(saved, OPERATOR) == saved
    assert [row[1] for row in reports.readable(saved, None)["sections"][0]["rows"]] == ["Nom masqué", "Nom masqué", "Normale"]


def test_a_visitor_reads_no_text_typed_by_a_person(platform):  # noqa: F811
    case = diagnosis(platform)
    proposal = platform.store.submit(case, "MAINTAIN", "Vu avec Nadia", plan(note="Prévenir Nadia"), OPERATOR)["proposal_id"]
    order = platform.store.decide(proposal, 1, "APPROVED", "Accord de Nadia", APPROVER, MODEL)["work_order_id"]
    platform.store.plan(order, 1, plan(note="Appeler Nadia", hours=5), OPERATOR)
    row = platform.store.decision_center(case)[0]
    read = {"proposal": row, "events": platform.store.history(prediction=case)}
    assert str(read).count("Nadia") == 5  # Reason, two notes, decision, and the decision again in the journal.
    assert "Nadia" not in str(reports.masked(read)) and str(read).count("Nadia") == 5
    saved = {"sections": reports._planned(row)}
    assert "Nadia" in str(saved) and "Nadia" not in str(reports.readable(saved, None))
    fleet = {"context": "SCANIA", "submitted_by": "omar", "reason": "Score au-dessus du seuil"}
    assert reports.masked(fleet)["reason"] == fleet["reason"]  # Written by the software.


def test_a_visitor_does_not_read_who_approved_a_public_document(server, monkeypatch):  # noqa: F811
    row = {"title": "Notice", "owner": "Éditeur", "submitted_by": "omar", "decided_by": "amina", "decision_reason": "Relu par Nadia"}
    monkeypatch.setattr(server.platform.library, "list", lambda user: {"documents": [row]})
    assert call(server, "/api/documents", cookie=sign_in(server, "omar"))[2]["documents"] == [row]
    shown = call(server, "/api/documents")[2]["documents"][0]
    assert shown["owner"] == "Éditeur" and not {"omar", "amina", "Relu par Nadia"} & set(shown.values())


def test_resources_need_an_account_over_http(server):  # noqa: F811
    new = {"name": "Équipe B", "kind": "PERSON", "quantity": 1, "note": None, "version": 0}
    assert call(server, "/api/resources")[0] == 403 and call(server, "/api/resources/save", new)[0] == 403
    cookie = sign_in(server, "omar")
    assert call(server, "/api/resources/save", new, cookie)[0] == 200 and call(server, "/api/resources/save", new, cookie)[0] == 409
    assert call(server, "/api/resources", cookie=cookie)[2]["resources"][0]["name"] == "Équipe B"
    assert call(server, "/api/monitoring")[2]["drift"]["status"] == "NOT_ENOUGH_DATA"


# Backup
def test_a_backup_gives_the_same_records_and_never_overwrites(platform, tmp_path):  # noqa: F811
    store = platform.store  # noqa: F811
    approve(platform, submit(platform, diagnosis(platform)))
    store.login("amina", PASSWORD)
    (store.path.parent / "documents").mkdir()
    (store.path.parent / "documents/a.txt").write_text("consigne", encoding="utf-8")
    folder = tmp_path / "sauvegardes #1"
    restored = tmp_path / "restauration #1"
    saved = backup.create(store.path, folder)
    result = backup.restore(saved, restored)
    copy = Store(result["database"])
    assert copy.decision_center() == store.decision_center() and copy.audit() == store.audit() and result["rows"]["sessions"] == 0
    assert (restored / "documents/a.txt").read_text(encoding="utf-8") == "consigne" and copy.login("amina", PASSWORD)
    with pytest.raises(ValueError, match="écrase"):
        backup.restore(saved, restored)
    assert [path.name for path in folder.iterdir()] == [saved.name]
    for command, code in ((["verify", saved], 0), (["restore", saved, tmp_path / "third"], 0), (["restore", saved, tmp_path / "third"], 1)):
        assert subprocess.run([sys.executable, "-m", "src.backup", *map(str, command)], cwd=registry.ROOT, capture_output=True).returncode == code


def test_a_changed_backup_is_refused(platform, tmp_path):  # noqa: F811
    saved = backup.create(platform.store.path, tmp_path / "backups")
    with ZipFile(saved) as archive:
        content = {name: archive.read(name) for name in archive.namelist()}
    manifest = json.loads(content["manifest.json"])

    def rewritten(files):
        path = tmp_path / "changed.zip"
        with ZipFile(path, "w") as archive:
            for name, value in files.items():
                archive.writestr(name, value)
        return path
    for files in (content | {backup.DATABASE: content[backup.DATABASE] + b"x"}, content | {"extra.txt": b"x"},
                  content | {"documents/../../out.txt": b"", "manifest.json": json.dumps(manifest | {
                      "sha256": manifest["sha256"] | {"documents/../../out.txt": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}})}):
        with pytest.raises(ValueError):
            backup.verify(rewritten(files))
    assert not (tmp_path / "out.txt").exists()


# Request limit
def test_the_limit_counts_one_address_in_one_sliding_minute(monkeypatch):
    moment = [0.0]
    monkeypatch.setattr(dashboard_server, "monotonic", lambda: moment[0])
    limit = dashboard_server.RateLimit()
    assert [limit.accept("a", 2) for _ in range(3)] == [True, True, False] and limit.accept("b", 2)
    moment[0] = 60.0
    assert limit.accept("a", 2)
    shared = dashboard_server.RateLimit()
    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(lambda _: shared.accept("a", 20), range(50))) == 20


def test_too_many_requests_get_a_clear_answer(server, monkeypatch):  # noqa: F811
    monkeypatch.setattr(dashboard_server, "MAXIMUM_LOGINS", 2)
    wrong = {"username": "nobody", "password": "x"}
    assert [call(server, "/api/login", wrong)[0] for _ in range(3)][-1] == 429
    status, headers, body = call(server, "/api/login", wrong)
    assert (status, headers["Retry-After"]) == (429, "60") and "Attendez" in body["error"]
    # Windows cut some of these answers when the refused body was left unread.
    assert {call(server, "/api/login", wrong | {"password": "x" * 4000})[0] for _ in range(40)} == {429}
    assert call(server, "/api/health")[0] == 200  # Reading is not limited.


def test_a_picture_model_without_its_public_weights_is_announced(tmp_path, monkeypatch, capsys):
    from dashboard import server
    from src.prediction.vision import numpy_clip
    from src.rag import manufacturing
    folder = tmp_path / "vision"
    folder.mkdir()
    monkeypatch.setattr(registry, "entry", lambda name: (folder if name == "vision_defects" else tmp_path / "absent", "0" * 64))
    monkeypatch.setattr(numpy_clip, "DEFAULT_WEIGHTS", tmp_path / "absent.safetensors")
    monkeypatch.setattr(manufacturing, "DEFAULT_INDEX", tmp_path / "absent")
    assert server.load_platform(None, tmp_path / "app" / "test.sqlite3").inspector is None
    assert "CLIP weights are not in the local cache" in capsys.readouterr().out
