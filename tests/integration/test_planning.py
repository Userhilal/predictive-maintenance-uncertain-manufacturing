"""Submission, approval by another person, schedule and database upgrade. The model output is written by hand."""
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
from threading import Barrier

import pytest

from dashboard.platform_api import Platform
from src import reports
from src.decision_support import planning
from src.manufacturing.fusion import aggregate
from src.store import VISITOR, Conflict, PlanConflict, Store

PASSWORD = "only-for-unit-tests"
APPROVER, OPERATOR = {"username": "amina", "role": "approver"}, {"username": "omar", "role": "operator"}
MODEL = "m" * 64
DAY = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")
VALUES = {"equipment_id": "Tour 1", "context": "USER_SCENARIO", "provenance": "hypothèse de test", "currency": "MAD",
          "criticality": "LOW", "failures": {"OSF": {"downtime_hours": 2, "direct_cost": 100}}, "downtime_cost_per_hour": 50, "budget": 10000}


def plan(**changes):
    return {"priority": "MEDIUM", "start": f"{DAY}T08:00", "hours": 4, "resources": ["Équipe A"], "assignee": None, "note": None} | changes


class StubModes:
    sha256 = MODEL


@pytest.fixture
def platform(tmp_path):
    store = Store(tmp_path / "plan.sqlite3")
    for user in (APPROVER, OPERATOR, {"username": "salma", "role": "approver"}):
        store.add_user(user["username"], PASSWORD, user["role"])
    return Platform(store, modes=StubModes())


def diagnosis(platform, values=VALUES, detected=("OSF",)):
    prediction = {"status": "FAILURE_DETECTED", "detected": list(detected), "uncertain": [], "package_sha256": MODEL,
                  "modes": [{"mode": mode, "reliability": "HIGH_ON_BENCHMARK"} for mode in detected]}
    identifier = platform.store.record_diagnosis({"record": {}, "prediction": prediction, "recommendations": [], "visual": None,
                                                  "fusion": aggregate(prediction), "assessment": None}, "omar")
    if values:
        platform.assess(identifier, values, "omar")
    return identifier


def submit(platform, identifier, user=OPERATOR, action="MAINTAIN", **changes):
    return platform.store.submit(identifier, action, "Usure visible", plan(**changes), user)["proposal_id"]


def approve(platform, proposal, user=APPROVER, decision="APPROVED"):
    return platform.store.decide(proposal, 1, decision, "Vérifié", user, MODEL)["work_order_id"]


def test_a_diagnosis_goes_through_submission_approval_and_planning(platform):
    identifier = diagnosis(platform)
    order = approve(platform, submit(platform, identifier))
    row, = platform.store.decision_center()
    assert (row["context"], row["equipment"], row["submitted_by"], row["decided_by"]) == ("MANUFACTURING", "Tour 1", "omar", "amina")
    assert row["plan"]["route"] == "MAINTENANCE" and row["plan"]["outside_route"] is False and row["work_order_plan"] == row["plan"]
    platform.store.plan(order, 1, plan(start=f"{DAY}T14:00", assignee="Karim"), OPERATOR)
    with pytest.raises(Conflict, match="a changé"):
        platform.store.plan(order, 1, plan(), OPERATOR)
    planned, = platform.store.decision_center()
    assert planned["work_order_plan"]["assignee"] == "Karim" and planned["plan"]["assignee"] is None  # The approved plan stays readable.
    assert [row["action"] for row in platform.store.history(prediction=identifier)] == [
        "DIAGNOSIS_RECORDED", "IMPACT_ASSESSED", "PROPOSAL_CREATED", "PROPOSAL_APPROVED", "WORK_ORDER_CREATED", "WORK_ORDER_PLANNED"]


def test_nobody_validates_their_own_proposal(platform):
    proposal = submit(platform, diagnosis(platform), user=APPROVER)
    with pytest.raises(PermissionError, match="autre personne"):
        approve(platform, proposal)
    assert approve(platform, proposal, user={"username": "salma", "role": "approver"})


def test_a_proposal_needs_a_signed_in_person_and_an_assessment(platform):
    with pytest.raises(PermissionError):
        submit(platform, diagnosis(platform), user=None)
    with pytest.raises(ValueError, match="impact"):
        submit(platform, diagnosis(platform, values=None))
    with pytest.raises(ValueError, match="intervention"):
        submit(platform, diagnosis(platform), action="STOP_MACHINE")
    assert platform.store.decision_center() == []


def test_an_action_outside_the_route_is_marked_for_the_approver(platform):
    submit(platform, diagnosis(platform), action="REPLACE")
    assert platform.store.decision_center()[0]["plan"]["outside_route"] is True


def test_one_active_proposal_per_analysis_and_a_new_one_after_a_refusal(platform):
    identifier = diagnosis(platform)
    first = submit(platform, identifier)
    with pytest.raises(Conflict, match="déjà"):
        submit(platform, identifier)
    assert approve(platform, first, decision="REJECTED") is None
    assert submit(platform, identifier) != first


def test_new_evidence_withdraws_a_waiting_proposal_and_cannot_change_an_approved_one(platform):
    identifier = diagnosis(platform)
    submit(platform, identifier)
    platform.record_visual(identifier, {"status": "NO_VISIBLE_ANOMALY", "label": None, "image_sha256": "i" * 64}, "cutting_tool", "omar")
    assert platform.store.decision_center()[0]["status"] == "SUPERSEDED"
    # The picture contradicts the readings, so the saved assessment now goes to a person.
    assert platform.store.prediction(identifier, "MANUFACTURING")["assessment"]["routing"]["route"] == "HUMAN_REVIEW"
    approve(platform, submit(platform, identifier, action="INSPECT"))
    for change in (lambda: platform.assess(identifier, None, "omar"), lambda: platform.record_visual(identifier, None, "unknown", "omar")):
        with pytest.raises(Conflict, match="déjà approuvée"):
            change()


def test_another_model_cannot_approve(platform):
    proposal = submit(platform, diagnosis(platform))
    with pytest.raises(Conflict, match="la machine"):
        platform.store.decide(proposal, 1, "APPROVED", "Vérifié", APPROVER, "x" * 64)


def test_overlapping_interventions_on_one_resource_are_reported(platform):
    for start in ("08:00", "10:00", "12:00"):
        submit(platform, diagnosis(platform), start=f"{DAY}T{start}", resources=["équipe a" if start == "10:00" else "Équipe A"])
    third, second, first = platform.store.decision_center()
    assert [row["with"] for row in first["conflicts"]] == ["proposal:2"]  # 12:00 starts exactly when 08:00 ends.
    assert [row["with"] for row in second["conflicts"]] == ["proposal:1", "proposal:3"] and third["conflicts"][0]["resources"]


def test_a_paused_order_can_resume_and_a_closed_one_keeps_its_plan(platform):
    order = approve(platform, submit(platform, diagnosis(platform)))
    for status in ("ON_HOLD", "IN_PROGRESS"):
        platform.store.advance(order, status, OPERATOR)
    platform.store.advance(order, "DONE", OPERATOR, note="Courroie contrôlée.")
    with pytest.raises(Conflict, match="fermé"):
        platform.store.plan(order, 4, plan(), OPERATOR)


@pytest.mark.parametrize("change, message", [
    ({"priority": "TOP"}, "priorité"), ({"hours": None}, "ensemble"), ({"start": None}, "ensemble"), ({"start": "demain"}, "valides"),
    ({"start": "2020-01-01T08:00"}, "passée"), ({"hours": 0}, "durée"), ({"resources": ["a"] * 11}, "10 ressources"),
    ({"resources": [3]}, "ressource"), ({"approved": True}, "planification")])
def test_an_invalid_plan_is_refused(change, message):
    with pytest.raises(ValueError, match=message):
        planning.check(plan(**change))


def test_a_plan_may_wait_for_its_date():
    assert planning.check(plan(start=None, hours=None))["start"] is None


# Who may change an analysis, and when
def test_only_the_author_or_an_approver_changes_the_analysis_of_a_waiting_proposal(platform):
    platform.store.add_user("nadia", PASSWORD, "operator")
    identifier = diagnosis(platform)
    submit(platform, identifier)
    before = platform.store.prediction(identifier, "MANUFACTURING")
    for actor in (VISITOR, "nadia", "inconnu"):
        for change in (lambda: platform.assess(identifier, None, actor), lambda: platform.record_visual(identifier, None, "unknown", actor)):
            with pytest.raises(PermissionError):
                change()
    assert platform.store.decision_center()[0]["status"] == "PENDING"
    assert platform.store.prediction(identifier, "MANUFACTURING") == before
    platform.assess(identifier, None, "amina")
    assert platform.store.decision_center()[0]["status"] == "SUPERSEDED"


def test_a_visitor_changes_only_a_visitor_analysis_without_proposal(platform):
    with pytest.raises(PermissionError, match="Connectez-vous"):
        platform.assess(diagnosis(platform, values=None), VALUES, VISITOR)
    stored = platform.store.prediction(1, "MANUFACTURING")
    own = platform.store.record_diagnosis({key: stored[key] for key in stored if key not in ("id", "created", "actor")}, VISITOR)
    platform.assess(own, VALUES, VISITOR)
    submit(platform, own)
    with pytest.raises(PermissionError, match="proposition attend"):
        platform.assess(own, None, VISITOR)
    with pytest.raises(ValueError, match="réservé"):
        platform.store.add_user("Visiteur local", PASSWORD, "approver")


def test_real_operating_values_require_an_account_and_stay_out_of_visitor_reports(platform):
    original = platform.store.prediction(diagnosis(platform, values=None), "MANUFACTURING")
    identifier = platform.store.record_diagnosis({key: value for key, value in original.items() if key not in ("id", "created", "actor")}, VISITOR)
    real = VALUES | {"context": "OWNER_OPERATING_INPUT"}
    with pytest.raises(PermissionError, match="valeurs d'exploitation"):
        platform.assess(identifier, real, VISITOR)
    platform.assess(identifier, real, OPERATOR["username"])
    with pytest.raises(PermissionError, match="valeurs d'exploitation"):
        platform.assess(identifier, None, VISITOR)
    record = platform.store.prediction(identifier, "MANUFACTURING")
    assert reports.masked(record)["assessment"] is None and reports.masked(record)["assessment_restricted"]
    saved = {"sections": reports._case(record["assessment"])}
    assert len(reports.readable(saved, OPERATOR)["sections"]) == 4
    assert reports.readable(saved, None)["sections"] == [{"title": "Impact de la panne", "notes": ["Connectez-vous pour lire les valeurs d'exploitation."]}]


def test_a_change_computed_from_an_older_record_is_refused(platform):
    identifier = diagnosis(platform)
    old = platform.store.prediction(identifier, "MANUFACTURING")
    platform.assess(identifier, VALUES | {"budget": 5}, "omar")
    payload = {key: old[key] for key in old if key not in ("id", "created", "actor")}
    with pytest.raises(Conflict, match="entre-temps"):
        platform.store.update_diagnosis(identifier, payload, "omar", before=old)
    assert platform.store.prediction(identifier, "MANUFACTURING")["assessment"]["inputs"]["budget"] == 5


# An intervention that is late or running
def started(platform, start, status="IN_PROGRESS"):
    """A work order whose saved start is `start`, as if the days had gone by."""
    order = approve(platform, submit(platform, diagnosis(platform)))
    platform.store.advance(order, status, OPERATOR)
    with closing(sqlite3.connect(platform.store.path)) as db, db:
        saved = json.loads(db.execute("SELECT plan FROM work_orders WHERE id=?", (order,)).fetchone()[0])
        db.execute("UPDATE work_orders SET plan=? WHERE id=?", (json.dumps(saved | {"start": start}), order))
    return order


def test_a_running_intervention_can_be_extended_but_keeps_its_start(platform):
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
    order = started(platform, yesterday)
    platform.store.plan(order, 2, plan(start=yesterday, hours=30, assignee="Karim"), OPERATOR)
    row, = platform.store.decision_center()
    assert (row["work_order_plan"]["start"], row["work_order_plan"]["hours"], row["work_order_plan"]["assignee"]) == (yesterday, 30, "Karim")
    with pytest.raises(ValueError, match="déjà finie"):
        platform.store.plan(order, 3, plan(start=yesterday, hours=2), OPERATOR)
    for moved in ({}, {"start": None, "hours": None}):
        with pytest.raises(ValueError, match="a commencé"):
            platform.store.plan(order, 3, plan(**moved), OPERATOR)


def test_a_late_intervention_that_has_not_started_can_move_only_forward(platform):
    past, older = ((datetime.now() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M") for days in (2, 5))
    order = started(platform, past, status="ON_HOLD")
    with pytest.raises(ValueError, match="passée"):
        platform.store.plan(order, 2, plan(start=older), OPERATOR)
    platform.store.plan(order, 2, plan(), OPERATOR)
    assert platform.store.decision_center()[0]["work_order_plan"]["start"] == f"{DAY}T08:00"


def test_a_resource_already_taken_needs_a_confirmation_kept_in_the_journal(platform):
    first = approve(platform, submit(platform, diagnosis(platform)))
    second = approve(platform, submit(platform, diagnosis(platform), start=f"{DAY}T14:00"))
    with pytest.raises(PlanConflict, match=f"Équipe A.*nº {first}"):
        platform.store.plan(second, 1, plan(start=f"{DAY}T10:00"), OPERATOR)
    platform.store.plan(second, 1, plan(start=f"{DAY}T10:00"), OPERATOR, accept_conflicts=True)
    event = platform.store.audit()["latest"][0]
    assert event["action"] == "WORK_ORDER_PLANNED" and "accepted_conflicts" in json.dumps(event)
    platform.store.plan(second, 2, plan(start=f"{DAY}T10:00", note="Précision"), OPERATOR)  # The accepted overlap is known.


# Report
def test_the_report_gathers_the_whole_case_and_the_human_decision(platform):
    prediction = {"status": "FAILURE_DETECTED", "detected": ["OSF"], "uncertain": [], "package_sha256": MODEL, "source": "SIMULATED", "model": "test",
                  "run_id": "test", "reasons": [], "score_semantics": "Ce score n'est pas une probabilité.", "modes": [
                      {"mode": "OSF", "name": "Surcharge mécanique", "status": "DETECTED", "score": .9, "threshold": .5, "reliability": "LOW",
                       "limitation": "Peu fiable.", "factors": [{"factor": "Couple", "value": "60 Nm", "median": "40 Nm", "score_change": .4}]}]}
    record = {"product_type": "L", "air_temperature_K": 298., "process_temperature_K": 308., "rotational_speed_rpm": 1350., "torque_Nm": 60., "tool_wear_min": 210.}
    source = {"title": "Consigne", "version": "1", "page": 4, "snippet": None, "recognised_text": True}
    identifier = platform.store.record_diagnosis({
        "record": record, "prediction": prediction, "visual": None, "fusion": aggregate(prediction), "assessment": None,
        "recommendations": [{"mode": "OSF", "status": "NO_VERIFIED_RECOMMENDATION", "message": "Aucune.", "evidence": []}],
        "documents": [{"mode": "OSF", "evidence": [source]}]}, "omar")
    option = {"direct_cost": 1000, "duration_hours": 10, "lead_time_days": 0, "expected_months": 12}
    platform.assess(identifier, VALUES | {
        "indirect_cost": 1234567, "options": {"repair": option, "replacement": option | {"direct_cost": 90000, "supplier_status": "UNAVAILABLE"}},
        "links": [{"source": "Tour 1", "target": "Presse <2>", "buffer_hours": 0, "share": 1}]}, "omar")

    def read():
        number = platform.report("MANUFACTURING", identifier, "omar")
        return platform.store.report(number), reports.html(platform.store.report(number))
    _, empty = read()
    assert "Aucune intervention n&#x27;a été proposée" in empty
    approve(platform, submit(platform, identifier, assignee="Karim"))
    report, page = read()
    assert [section["title"] for section in report["sections"]] == [
        "Mesures de la machine", "Prédiction du modèle", "Mesures qui ont le plus pesé", "Image", "Accord entre les mesures et l'image", "Incertitude",
        "Impact de la panne", "Effet sur les autres machines", "Analyse économique : réparer ou acheter", "Orientation de la décision",
        "Recommandations documentées", "Documents importés", "Avis sur l'inspection", "Intervention proposée", "Validation humaine", "Historique", "Provenance"]
    for text in ("1\u202f234\u202f767 MAD", "Hypothèses de l&#x27;utilisateur", "Aucun fournisseur disponible", "texte reconnu à vérifier",
                 "Texte réservé aux personnes connectées", "Karim", "Approuvée par amina", "nº 1, ouvert", "Presse &lt;2&gt;", "pas une probabilité"):
        assert text in page
    assert "e+0" not in page and "None" not in page


def test_a_report_without_an_assessment_says_that_nothing_was_supposed(platform):
    from src.reports import _case
    assert "Aucune n'est supposée" in _case(None)[0]["notes"][0]


# Database upgrade
OLD = """
CREATE TABLE users(username TEXT PRIMARY KEY, salt BLOB NOT NULL, hash BLOB NOT NULL, role TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE predictions(id INTEGER PRIMARY KEY, context TEXT NOT NULL, key TEXT UNIQUE, vehicle INTEGER, step REAL, payload TEXT NOT NULL,
  created TEXT NOT NULL, actor TEXT NOT NULL);
CREATE TABLE proposals(id INTEGER PRIMARY KEY, prediction_id INTEGER NOT NULL UNIQUE REFERENCES predictions,
  vehicle INTEGER NOT NULL, step REAL NOT NULL, action TEXT NOT NULL, reason TEXT NOT NULL, package_sha256 TEXT NOT NULL,
  status TEXT NOT NULL, version INTEGER NOT NULL, created TEXT NOT NULL);
CREATE TABLE decisions(id INTEGER PRIMARY KEY, proposal_id INTEGER NOT NULL UNIQUE REFERENCES proposals, decision TEXT NOT NULL,
  username TEXT NOT NULL REFERENCES users, reason TEXT NOT NULL, created TEXT NOT NULL);
CREATE TABLE work_orders(id INTEGER PRIMARY KEY, proposal_id INTEGER NOT NULL UNIQUE REFERENCES proposals, vehicle INTEGER NOT NULL,
  action TEXT NOT NULL, status TEXT NOT NULL, created TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES users);
INSERT INTO users VALUES('amina', x'00', x'00', 'approver', 't');
INSERT INTO predictions VALUES(4, 'SCANIA', 'k', 7, 10.0, '{"risk": {"score": 0.5}}', 't', 'omar');
INSERT INTO proposals VALUES(3, 4, 7, 10.0, 'INSPECT_COMPONENT_X', 'Seuil', 'p', 'APPROVED', 2, 't');
INSERT INTO decisions VALUES(5, 3, 'APPROVED', 'amina', 'Vu', 't');
INSERT INTO work_orders VALUES(9, 3, 7, 'INSPECT_COMPONENT_X', 'IN_PROGRESS', 't', 'amina');
"""


def test_an_older_database_is_upgraded_without_losing_a_row(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = sqlite3.connect(path)
    db.executescript(OLD)
    db.close()
    for _ in range(2):  # A second start changes nothing.
        row, = Store(path).decision_center()
        assert (row["id"], row["equipment"], row["submitted_by"], row["decided_by"], row["work_order_id"], row["work_order_status"]) == (
            3, "Véhicule 7", "omar", "amina", 9, "IN_PROGRESS")
    copy = sqlite3.connect(tmp_path / "old.before-v1.sqlite3")
    assert "context" not in {row[1] for row in copy.execute("PRAGMA table_info(proposals)")}
    assert copy.execute("SELECT COUNT(*) FROM work_orders").fetchone() == (1,)
    copy.close()
    Store(path).advance(9, "DONE", OPERATOR, note="Composant inspecté.")


def test_two_programs_may_add_the_closing_column_at_the_same_time(tmp_path, monkeypatch):
    path, together = tmp_path / "old.sqlite3", Barrier(2, timeout=20)
    Store(path)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("ALTER TABLE work_orders DROP COLUMN closing")
    look, seen = Store._has_closing, []

    def look_together(db):
        present = look(db)
        if not db.in_transaction:  # Both see the column missing before either adds it.
            seen.append(present)
            together.wait()
        return present

    monkeypatch.setattr(Store, "_has_closing", staticmethod(look_together))
    with ThreadPoolExecutor(2) as pool:
        assert len([store.decision_center() for store in pool.map(Store, [path, path])]) == 2
    assert seen == [False, False]
    with closing(sqlite3.connect(path)) as db:
        assert [row[1] for row in db.execute("PRAGMA table_info(work_orders)")].count("closing") == 1


def test_a_broken_older_database_is_left_as_it_was(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = sqlite3.connect(path)
    db.executescript(OLD + "INSERT INTO proposals VALUES(8, 99, 7, 10.0, 'X', 'Y', 'p', 'PENDING', 1, 't');")
    db.close()
    with pytest.raises(ValueError, match="Rien n'a été modifié"):
        Store(path)
    db = sqlite3.connect(path)
    assert db.execute("SELECT COUNT(*) FROM proposals").fetchone() == (2,)
    db.close()


def test_a_database_from_a_newer_version_is_refused(tmp_path):
    path = tmp_path / "new.sqlite3"
    db = sqlite3.connect(path)
    db.execute("PRAGMA user_version=99")
    db.close()
    with pytest.raises(ValueError, match="plus récente"):
        Store(path)


def test_the_assessment_is_stored_with_its_inputs(platform):
    identifier = diagnosis(platform)
    stored = platform.store.prediction(identifier, "MANUFACTURING")["assessment"]
    assert stored["inputs"] == VALUES and json.dumps(stored)
    assert platform.store.records()["records"][0]["equipment"] == "Tour 1"
    assert platform.store.monitoring()["routes"] == {"MAINTENANCE": 1}


# The end of an intervention
def declared(store):
    return {row["name"]: (row["quantity"], row["left"]) for row in store.resources()}


def test_a_finished_intervention_takes_its_parts_from_the_stock(platform):
    store = platform.store
    store.save_resource("Foret", "PART", 3, None, 0, OPERATOR)
    store.save_resource("Clé", "TOOL", 1, None, 0, OPERATOR)
    order = approve(platform, submit(platform, diagnosis(platform), resources=["foret", "Clé"]))
    row, = store.decision_center()
    assert row["planned_parts"] == ["Foret"] and declared(store)["Foret"] == (3, 2)
    store.advance(order, "IN_PROGRESS", OPERATOR)
    store.advance(order, "DONE", OPERATOR, note="Foret remplacé.")
    assert declared(store) == {"Foret": (2, 2), "Clé": (1, None)}  # Before, the used part came back in stock.
    row, = store.decision_center()
    assert row["closing"] | {"at": None} == {"note": "Foret remplacé.", "by": OPERATOR["username"], "at": None, "used": ["Foret"]}
    assert [event["action"] for event in store.audit()["latest"][:2]] == ["WORK_ORDER_UPDATED", "PART_USED"] and store.audit()["chain_intact"]


def test_an_unused_or_missing_part_does_not_change_the_stock(platform):
    store = platform.store
    store.save_resource("Foret", "PART", 0, None, 0, OPERATOR)
    store.save_resource("Joint", "PART", 4, None, 0, OPERATOR)
    order = approve(platform, submit(platform, diagnosis(platform), resources=["Foret", "Joint"]))
    store.advance(order, "IN_PROGRESS", OPERATOR)
    with pytest.raises(ValueError, match="prévues"):
        store.advance(order, "DONE", OPERATOR, note="Fini.", used=["Roulement"])
    with pytest.raises(Conflict, match="Foret"):  # A part that is not in the declared stock cannot have been used.
        store.advance(order, "DONE", OPERATOR, note="Fini.")
    store.advance(order, "DONE", OPERATOR, note="Simple nettoyage.", used=[])
    assert declared(store) == {"Foret": (0, 0), "Joint": (4, 4)}


@pytest.mark.parametrize("status", ["DONE", "CANCELLED"])
def test_closing_an_order_needs_a_written_reason(platform, status):
    order = approve(platform, submit(platform, diagnosis(platform)))
    platform.store.advance(order, "IN_PROGRESS", OPERATOR)
    for note in (None, "", "   ", "x" * 501):
        with pytest.raises(ValueError, match="Saisissez"):
            platform.store.advance(order, status, OPERATOR, note=note)
    assert platform.store.decision_center()[0]["work_order_status"] == "IN_PROGRESS"


def test_an_order_changed_by_somebody_else_is_not_closed(platform):
    order = approve(platform, submit(platform, diagnosis(platform)))
    platform.store.advance(order, "IN_PROGRESS", OPERATOR, version=1)
    platform.store.plan(order, 2, plan(resources=["Autre équipe"]), OPERATOR)
    with pytest.raises(Conflict, match="a changé"):
        platform.store.advance(order, "DONE", OPERATOR, note="Fini.", version=2)


def test_a_visitor_reads_neither_the_closing_note_nor_its_author(platform):
    order = approve(platform, submit(platform, diagnosis(platform)))
    platform.store.advance(order, "CANCELLED", OPERATOR, note="Machine de Karim vendue.")
    shown = json.dumps(reports.masked({"proposals": platform.store.decision_center()}), ensure_ascii=False)
    assert "Karim" not in shown and f'"by": "{OPERATOR["username"]}"' not in shown


@pytest.mark.parametrize("wrong", [[], {}, None, 3, "INCONNU"])
def test_an_action_or_a_status_of_any_type_is_refused_with_a_message(platform, wrong):
    """A list or an object used to end in an internal error (audit of 30 December 2026)."""
    identifier = diagnosis(platform)
    with pytest.raises(ValueError, match="Choisissez une intervention"):
        platform.store.submit(identifier, wrong, "Motif", plan(), OPERATOR)
    order = approve(platform, submit(platform, identifier))
    with pytest.raises(ValueError, match="Choisissez un état"):
        platform.store.advance(order, wrong, OPERATOR)


def test_an_open_intervention_stays_visible_behind_many_newer_closed_cases(platform):
    """The page reads the latest 100 cases. An intervention still open must never leave it."""
    order = approve(platform, submit(platform, diagnosis(platform)))
    for _ in range(105):
        approve(platform, submit(platform, diagnosis(platform)), decision="REJECTED")
    rows = platform.store.decision_center()
    assert order in {row["work_order_id"] for row in rows} and len(rows) == 101
