"""Decision store, evidence rules, reports and platform routes.

Hand-written results stand in for model output here, so these tests need no private asset.
The registered models are checked at the end, only when they are installed locally.
"""
import http.client
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Thread

import pytest

from dashboard.platform_api import Platform
from dashboard.server import DashboardServer
from src import registry, reports
from src.integration.evidence import Evidence
from src.manufacturing.fusion import aggregate
from src.manufacturing.predict import validate
from src.rag import manufacturing
from src.rag.groq import GroqError, GroqModel, Services
from src.store import Conflict, Store

APPROVER = {"username": "amina", "role": "approver"}
OPERATOR = {"username": "omar", "role": "operator"}
PASSWORD = "only-for-unit-tests"
RECORD = {"product_type": "L", "air_temperature_K": 298.0, "process_temperature_K": 308.0,
          "rotational_speed_rpm": 1500.0, "torque_Nm": 40.0, "tool_wear_min": 100.0}


def evaluation(step=10.0, score=.5, vehicle=7, package="p" * 64):
    return {
        "source": "unit test", "vehicle": vehicle, "observation_step": step, "readouts_used": 4,
        "readouts_available": 9, "missing_sensor_values": 0, "specifications": {"Spec_0": "Cat0"}, "warnings": [],
        "risk": {"score": score, "threshold": .2, "level": "REVIEW" if score >= .2 else "ROUTINE", "horizon": 48,
                 "unit": "anonymized time steps", "policy": "Test rule", "policy_evaluation": {
                     "true_positives": 1, "flagged_known": 2, "recorded_repairs": 3}},
        "survival": {"horizons": [{"horizon": 6, "cox_ph": .1, "weibull_aft": .2}]},
        "remaining_time": {"unit": "anonymized time steps", "target": "Time to first recorded repair",
                           "q10": 5., "median": 50., "q90": 700., "beyond_observed_follow_up": ["q90"]},
        "proposal": {"action": "INSPECT_COMPONENT_X", "reason": "Above threshold"} if score >= .2 else None,
        "provenance": {"c1_package_sha256": package, "survival_parameters_sha256": "s" * 64,
                       "source_sha256": {"train.csv": "0" * 64}}}


@pytest.fixture
def store(tmp_path):
    store = Store(tmp_path / "platform.sqlite3")
    store.add_user("amina", PASSWORD, "approver")
    store.add_user("omar", PASSWORD, "operator")
    return store


def decide(store, proposal, decision="APPROVED", user=APPROVER, version=1, package="p" * 64, reason="Checked"):
    return store.decide(proposal["id"], version, decision, reason, user, package)


def test_repeated_evaluation_creates_one_prediction_and_one_proposal(store):
    first, second = store.record_evaluation(evaluation(), "omar"), store.record_evaluation(evaluation(), "omar")
    assert first == second
    assert len(store.decision_center()) == 1
    assert store.decision_center()[0]["status"] == "PENDING"


def test_low_score_creates_no_proposal(store):
    assert store.record_evaluation(evaluation(score=.1), "omar")[1] is None
    assert store.decision_center() == []


def test_only_an_approver_can_decide(store):
    proposal = store.record_evaluation(evaluation(), "omar")[1]
    for user in (None, OPERATOR):
        with pytest.raises(PermissionError):
            decide(store, proposal, user=user)
    with pytest.raises(ValueError, match="motif"):
        decide(store, proposal, reason=" ")
    assert store.decision_center()[0]["status"] == "PENDING"


def test_approval_opens_one_work_order_and_survives_a_restart(store):
    proposal = store.record_evaluation(evaluation(), "omar")[1]
    order = decide(store, proposal)["work_order_id"]
    with pytest.raises(Conflict, match="déjà approuvée"):
        decide(store, proposal, version=2)
    reopened = Store(store.path).decision_center()[0]
    assert (reopened["status"], reopened["work_order_id"], reopened["decided_by"]) == ("APPROVED", order, "amina")


def test_simultaneous_approvals_open_one_work_order(store):
    proposal = store.record_evaluation(evaluation(), "omar")[1]

    def attempt(_):
        try:
            return decide(store, proposal)["work_order_id"]
        except Conflict:
            return None
    with ThreadPoolExecutor(6) as pool:
        orders = [order for order in pool.map(attempt, range(6)) if order]
    assert len(orders) == 1
    assert store.monitoring()["work_orders"] == {"OPEN": 1}


def test_rejection_opens_no_work_order(store):
    proposal = store.record_evaluation(evaluation(), "omar")[1]
    assert decide(store, proposal, "REJECTED")["work_order_id"] is None
    assert store.monitoring()["work_orders"] == {}


def test_stale_proposals_cannot_be_approved(store):
    old = store.record_evaluation(evaluation(step=10.), "omar")[1]
    new = store.record_evaluation(evaluation(step=20.), "omar")[1]
    with pytest.raises(Conflict, match="déjà remplacée"):
        decide(store, old, version=2)
    with pytest.raises(Conflict, match="Un autre modèle"):
        decide(store, new, package="q" * 64)
    with pytest.raises(Conflict, match="a changé"):
        decide(store, new, version=9)
    _, proposal, historical = store.record_evaluation(evaluation(step=15.), "omar")
    assert proposal is None and historical


def test_a_newer_low_score_withdraws_the_pending_proposal(store):
    store.record_evaluation(evaluation(step=10.), "omar")
    store.record_evaluation(evaluation(step=20., score=.1), "omar")
    assert store.decision_center()[0]["status"] == "SUPERSEDED"


def test_work_order_lifecycle(store):
    order = decide(store, store.record_evaluation(evaluation(), "omar")[1])["work_order_id"]
    with pytest.raises(PermissionError):
        store.advance(order, "IN_PROGRESS", None)
    with pytest.raises(Conflict):
        store.advance(order, "DONE", OPERATOR, note="Fini.")
    store.advance(order, "IN_PROGRESS", OPERATOR)
    store.advance(order, "DONE", OPERATOR, note="Composant inspecté, aucun défaut.")
    with pytest.raises(Conflict):
        store.advance(order, "CANCELLED", OPERATOR, note="Doublon.")
    assert [row["action"] for row in store.history(7)][-2:] == ["WORK_ORDER_UPDATED"] * 2


def test_audit_log_is_append_only_and_detects_tampering(store):
    store.record_evaluation(evaluation(), "omar")
    assert store.audit()["chain_intact"]
    db = sqlite3.connect(store.path)
    try:
        for statement in ("UPDATE audit SET actor='x'", "DELETE FROM audit"):
            with pytest.raises(sqlite3.IntegrityError):
                db.execute(statement)
        db.execute("DROP TRIGGER audit_no_update")
        db.execute("UPDATE audit SET actor='x' WHERE seq=1")
        db.commit()
    finally:
        db.close()
    assert not store.audit()["chain_intact"]


def test_sign_in_and_lockout(store):
    token = store.login("amina", PASSWORD)
    assert store.session(token) == APPROVER
    store.logout(token)
    assert store.session(token) is None
    for _ in range(5):
        assert store.login("amina", "wrong password") is None
    assert store.login("amina", PASSWORD) is None
    assert store.login("nobody", PASSWORD) is None
    assert PASSWORD.encode() not in store.path.read_bytes()
    with pytest.raises(ValueError):
        store.add_user("short", "tiny", "operator")


# Evidence rules
def tabular(status="FAILURE_DETECTED", *detected):
    return {"status": status, "detected": list(detected), "uncertain": []}


def visual(status="VISIBLE_ANOMALY", label=None):
    return {"status": status, "label": label}


@pytest.mark.parametrize("readings, picture, component, state, inspect", [
    (tabular("NO_FAILURE_DETECTED"), None, "unknown", "TABULAR_ONLY", False),
    (tabular("FAILURE_DETECTED", "OSF"), None, "unknown", "TABULAR_ONLY", True),
    (tabular("INSUFFICIENT_INFORMATION"), None, "unknown", "INSUFFICIENT_EVIDENCE", True),
    (tabular("OUT_OF_DISTRIBUTION"), visual(label="Crack"), "cutting_tool", "INSUFFICIENT_EVIDENCE", True),
    (tabular("FAILURE_DETECTED", "OSF"), visual(label="Crack"), "cutting_tool", "TABULAR_WITH_VISUAL", True),
    (tabular("FAILURE_DETECTED", "OSF"), visual(), "cutting_tool", "TABULAR_WITH_INCONCLUSIVE_VISUAL", True),
    (tabular("FAILURE_DETECTED", "OSF"), visual("POOR_QUALITY"), "cutting_tool", "TABULAR_WITH_INCONCLUSIVE_VISUAL", True),
    (tabular("FAILURE_DETECTED", "OSF"), visual("UNSUPPORTED_IMAGE"), "cutting_tool", "UNSUPPORTED_MODALITY", True),
    (tabular("FAILURE_DETECTED", "OSF"), visual("NO_VISIBLE_ANOMALY"), "cutting_tool", "POTENTIAL_CONTRADICTION", True),
    (tabular("NO_FAILURE_DETECTED"), visual(), "unknown", "POTENTIAL_CONTRADICTION", True),
    (tabular("NO_FAILURE_DETECTED"), visual("NO_VISIBLE_ANOMALY"), "unknown", "TABULAR_WITH_VISUAL", False),
    (tabular("FAILURE_DETECTED", "HDF"), visual(label="Crack"), "cutting_tool", "UNSUPPORTED_MODALITY", True),
    (tabular("FAILURE_DETECTED", "OSF"), visual(label="Crack"), "unknown", "UNSUPPORTED_MODALITY", True),
])
def test_evidence_states_never_combine_scores(readings, picture, component, state, inspect):
    result = aggregate(readings, picture, component)
    assert (result["state"], result["human_inspection_recommended"]) == (state, inspect)
    assert result["combined_score"] is None and result["notes"]


def test_readings_are_never_filled_in_or_guessed():
    assert validate(RECORD) == []
    assert validate({**RECORD, "torque_Nm": None}) == ["torque_Nm"]
    for change in ({"product_type": "X"}, {"torque_Nm": -1}, {"torque_Nm": "40"}, {"torque_Nm": float("nan")},
                   {"torque_Nm": True}, {"air_temperature_K": 25.0}, {"failure": "HDF"}):
        with pytest.raises(ValueError):
            validate(RECORD | change)


def test_missing_manual_index_gives_no_recommendation():
    row, = manufacturing.unavailable(["HDF"])
    assert row["status"] == "NO_VERIFIED_RECOMMENDATION" and row["evidence"] == []


def test_reports_escape_content_and_keep_the_audit_trail(store):
    identifier, proposal, _ = store.record_evaluation(evaluation(), "omar")
    decide(store, proposal, reason="<script>alert(1)</script>")
    report = reports.scania(store.prediction(identifier, "SCANIA"), store.decision_center()[0], store.history(7))
    page = reports.html(store.report(store.save_report("SCANIA", identifier, report, "omar")))
    assert "<script>" not in page and "&lt;script&gt;" in page
    assert "pas une probabilité" in page and "Proposition approuvée" in page and "au-delà de tout suivi observé" in page


def test_a_fleet_report_shows_the_planned_intervention(store):
    identifier, proposal, _ = store.record_evaluation(evaluation(), "omar")
    decide(store, proposal, reason="Contrôle utile")
    order = store.decision_center()[0]["work_order_id"]
    store.plan(order, 1, {"priority": "HIGH", "start": "2099-01-05T08:00", "hours": 2, "resources": ["Atelier"], "assignee": None, "note": None}, APPROVER)
    report = reports.scania(store.prediction(identifier, "SCANIA"), store.decision_center()[0], store.history(7))
    rows = {row[0]: row[1] for section in report["sections"] for row in section.get("rows", []) if section["title"].startswith("Proposition")}
    assert rows["Début prévu"] == "2099-01-05 à 08:00" and rows["Ressources"] == "Atelier" and rows["Responsable"] == "Non désigné"
    seen = {row[0]: row[1] for section in reports.readable({"sections": report["sections"]}, None)["sections"] for row in section.get("rows", [])}
    assert seen["Ressources"] == reports.HIDDEN


def test_records_list_each_analysis_with_its_newest_report(store):
    assert store.records() == {"total": 0, "records": []}
    identifier, _, _ = store.record_evaluation(evaluation(), "omar")
    prediction = tabular("FAILURE_DETECTED", "OSF") | {"package_sha256": "p" * 64}
    diagnosis = store.record_diagnosis({"prediction": prediction, "visual": None}, "omar")
    for _ in range(2):
        newest = store.save_report("SCANIA", identifier, {"title": "x"}, "omar")
    latest, first = store.records()["records"]
    assert (latest["id"], latest["detected"], latest["report_id"]) == (diagnosis, ["OSF"], None)
    assert (first["id"], first["level"], first["score"], first["report_id"]) == (identifier, "REVIEW", .5, newest)
    assert store.records(limit=1) == {"total": 2, "records": [latest]}


def test_removing_a_picture_keeps_the_prediction_and_leaves_a_trace(store):
    platform, prediction = Platform(store), tabular("FAILURE_DETECTED", "OSF") | {"package_sha256": "p" * 64}
    identifier = store.record_diagnosis({"record": RECORD, "prediction": prediction, "recommendations": [], "visual": None}, "omar")
    platform.record_visual(identifier, visual() | {"image_sha256": "i" * 64}, "mechanical_part", "omar")
    after = platform.record_visual(identifier, None, "unknown", "omar")
    assert after["visual"] is None and after["fusion"]["state"] == "TABULAR_ONLY" and after["prediction"] == prediction
    assert [row["action"] for row in store.audit()["latest"]][:2] == ["IMAGE_EVIDENCE_REMOVED", "IMAGE_EVIDENCE_ADDED"]


# Routes
class StubFleet:
    sha256 = "p" * 64

    def evaluate(self, vehicle, step):
        if vehicle != 7:
            raise ValueError("Select a vehicle from the replay fleet.")
        return evaluation(step=float(step))


@pytest.fixture
def server(store):
    with DashboardServer(0, Evidence(), platform=Platform(store, fleet=StubFleet())) as app:
        worker = Thread(target=app.serve_forever, daemon=True)
        worker.start()
        try:
            yield app
        finally:
            app.shutdown()
            worker.join()


def call(server, path, payload=None, cookie=None, **extra):
    connection = http.client.HTTPConnection(server.authority, timeout=10)
    headers = {"Content-Type": "application/json", **({"Cookie": cookie} if cookie else {}), **extra}
    try:
        connection.request("GET" if payload is None else "POST", path,
                           None if payload is None else json.dumps(payload), headers)
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), json.loads(response.read())
    finally:
        connection.close()


def sign_in(server, name):
    status, headers, _ = call(server, "/api/login", {"username": name, "password": PASSWORD})
    assert status == 200 and "HttpOnly" in headers["Set-Cookie"] and "SameSite=Strict" in headers["Set-Cookie"]
    return headers["Set-Cookie"].split(";")[0]


def test_a_visitor_never_replaces_the_waiting_proposal_of_a_vehicle(store):
    waiting = store.record_evaluation(evaluation(step=10.), "omar")[1]
    newer = store.record_evaluation(evaluation(step=20.), "visiteur local")
    assert newer[1] is None and store.waiting_proposal(7) == waiting["id"]
    assert [row["status"] for row in store.decision_center()] == ["PENDING"]
    # The same newer readout, evaluated by a signed-in person, does replace it.
    assert store.record_evaluation(evaluation(step=20.), "omar")[1]["status"] == "PENDING"
    assert sorted(row["status"] for row in store.decision_center()) == ["PENDING", "SUPERSEDED"]


def test_groq_check_is_reserved_to_accounts_and_reports_what_really_happened(server, monkeypatch):
    assert call(server, "/api/groq/check", {})[0] == 403
    omar = sign_in(server, "omar")
    status, _, reply = call(server, "/api/groq/check", {}, omar)
    assert status == 503 and "pas configuré" in reply["error"]
    assert call(server, "/api/groq/check", {"text": "x" * 80}, omar)[0] == 413

    class Refused:
        """SIMULATED provider failure."""
        def complete(self, *args, **options):
            raise GroqError("Groq a refusé la clé ou ses droits d'accès.")

    monkeypatch.setenv("GROQ_ALLOW_AGENT", "1")
    monkeypatch.setattr(server, "groq", Services({"text": GroqModel(Refused(), "simulated")}, {
        "text": {"state": "MODEL_AVAILABLE"}, "vision": {"provider": "Groq", "model": None, "state": "MODEL_NOT_CONFIGURED"}}))
    assert call(server, "/api/health")[2]["groq"]["agent"]["state"] == "CONFIGURED"
    states = call(server, "/api/groq/check", {}, omar)[2]["groq"]
    assert states["agent"]["state"] == "FAILING" and "refusé la clé" in states["agent"]["problem"] and states["vision"]["state"] == "MODEL_NOT_CONFIGURED"
    assert call(server, "/api/groq/check", {}, omar)[0] == 429


def test_approval_over_http(server):
    evaluated = call(server, "/api/fleet/evaluate", {"vehicle": 7, "step": 10})[2]
    order = {"proposal": evaluated["recorded_proposal"]["id"], "version": 1, "decision": "APPROVED", "reason": "Checked"}
    assert call(server, "/api/decisions/decide", order)[0] == 403
    assert call(server, "/api/decisions/decide", order, sign_in(server, "omar"))[0] == 403
    approver = sign_in(server, "amina")
    assert call(server, "/api/decisions/decide", order, approver, Origin="https://other.example")[0] == 403
    status, _, decided = call(server, "/api/decisions/decide", order, approver)
    assert status == 200 and decided["work_order_id"]
    assert call(server, "/api/decisions/decide", order, approver)[0] == 409
    assert call(server, "/api/platform")[2]["audit"]["latest"] == []
    assert call(server, "/api/platform", cookie=approver)[2]["audit"]["latest"]


@pytest.mark.parametrize("path, payload, expected", [
    ("/api/login", {"username": "amina", "password": "wrong"}, 403),
    ("/api/login", {"username": ["amina"], "password": {}}, 403),
    ("/api/login", {"username": "amina"}, 400),
    ("/api/fleet/evaluate", {"vehicle": 8, "step": 10}, 400),
    ("/api/fleet/evaluate", {"vehicle": 7}, 400),
    ("/api/fleet/report", {"evaluation": 10 ** 30}, 400),
    ("/api/fleet/report", {"evaluation": [1]}, 400),
    ("/api/decisions/decide", {"proposal": True, "version": 1, "decision": "APPROVED", "reason": "x"}, 400),
    ("/api/manufacturing/predict", {"record": RECORD}, 503),
    ("/api/manufacturing/documents", {"question": "wear"}, 503),
    ("/api/reports?id=999", None, 400),
    ("/api/fleet/vehicle?id=x", None, 400),
])
def test_bad_requests_get_a_clear_status(server, path, payload, expected):
    status, _, body = call(server, path, payload)
    assert status == expected and body["error"]


# Registered models
def installed(name):
    return pytest.mark.skipif(not registry.entry(name)[0].exists(), reason=f"{name} is not installed locally")


def test_an_unusual_mix_of_readings_is_not_called_absent_from_the_training_data():
    """The distance shows a reading farther than every training reading. It does not show that this mix never existed."""
    import numpy as np

    from src.manufacturing import data
    from src.manufacturing.predict import ModePredictor

    model, values = object.__new__(ModePredictor), [300.0, 310.0, 1500.0, 40.0, 100.0]
    bounds = dict(zip(data.FIELDS, values, strict=True))
    model.support = {"minimum": {k: v - 9 for k, v in bounds.items()}, "maximum": {k: v + 9 for k, v in bounds.items()},
                     "temperature_gap_K": [5, 15], "joint_centre": np.zeros(5), "joint_precision": np.eye(5), "joint_distance_limit": 1.0}
    (reason,) = model._outside(values)
    assert "plus atypique que tous les relevés d'entraînement" in reason and "n'existe pas" not in reason
    model.support["joint_distance_limit"] = 1e9
    assert model._outside(values) == []


@installed("ai4i_modes")
def test_registered_mode_model_abstains_outside_its_range():
    from src.manufacturing.predict import ModePredictor

    model = ModePredictor(*registry.entry("ai4i_modes"))
    assert model.predict({**RECORD, "torque_Nm": None})["status"] == "INSUFFICIENT_INFORMATION"
    outside = model.predict({**RECORD, "torque_Nm": 500.0})
    assert outside["status"] == "OUT_OF_DISTRIBUTION" and outside["detected"] == []
    assert next(row for row in outside["modes"] if row["mode"] == "RNF")["status"] == "UNSUPPORTED"


@installed("ai4i_modes")
def test_installed_mode_model_gives_its_published_validation_counts_again():
    from src.manufacturing import ai4i_data as data
    from src.manufacturing.predict import ModePredictor
    from src.manufacturing.train_modes import evaluate

    if not data.RAW.exists():
        pytest.skip("the AI4I file is not installed locally")
    model, held = ModePredictor(*registry.entry("ai4i_modes")), data.load()["validation"]
    scores = model._scores(held["type"], held["values"])
    for mode, published in model.package["validation"]["per_mode"].items():
        score, threshold = scores[mode].mean(axis=0), model.package["thresholds"][mode]
        measured = evaluate(held["labels"][:, data.MODES.index(mode)], score, score >= threshold, threshold)
        assert measured["confusion"] == published["confusion"] and measured["pr_auc"] == pytest.approx(published["pr_auc"])


@installed("ai4i_modes")
def test_changed_package_is_refused():
    from src.manufacturing.predict import ModePredictor

    with pytest.raises(ValueError):
        ModePredictor(registry.entry("ai4i_modes")[0], "0" * 64)


@installed("scania_c1")
def test_replay_does_not_use_later_readouts():
    from src.fleet import Fleet

    fleet = Fleet(*registry.entry("scania_c1"), *registry.entry("scania_survival"))
    vehicle = next(iter(fleet.rows))
    start, stop = fleet.rows[vehicle]
    step = float(fleet.times[start + 5])
    before = fleet.evaluate(vehicle, step)
    cox = before["survival"]["cox_explanation"]
    assert sum(item["contribution"] for item in cox["drivers"]) + cox["other_contributions"] == pytest.approx(cox["log_relative_hazard"])
    assert all(row["spread"] == pytest.approx(abs(row["cox_ph"] - row["weibull_aft"])) for row in before["survival"]["horizons"])
    assert not before["survival"]["calibrated"]
    changed = fleet.x[:stop].copy()
    changed[start + 6:stop] = -1
    fleet.x = changed
    assert fleet.evaluate(vehicle, step) == before


@installed("scania_c1")
def test_vehicle_list_pages_and_sorts_by_last_score():
    from src.fleet import Fleet

    fleet = Fleet(*registry.entry("scania_c1"), *registry.entry("scania_survival"))
    page = fleet.vehicles(by_risk=True, limit=4)
    scores = [row["last_score"] for row in page["vehicles"]]
    assert scores == sorted(scores, reverse=True) and page["total"] == len(fleet.rows)
    assert fleet.vehicles(by_risk=True, limit=2, offset=2)["vehicles"] == page["vehicles"][2:]
    assert sum(page["spread"]) == page["total"] and len(page["spread"]) == 25  # The drawing counts every vehicle once.
    first = page["vehicles"][0]
    assert fleet.evaluate(first["vehicle"], first["last_step"])["risk"]["score"] == pytest.approx(first["last_score"])


def test_a_value_of_any_type_gets_an_answer(server):
    """A list where a word is expected used to cut the connection without any answer."""
    cookie = sign_in(server, "omar")
    card = {name: "x" for name in ("title", "collection", "owner", "version", "rights", "confidentiality")}
    for wrong in ({}, [], [1], {"a": 1}, None, 1, True):
        assert call(server, "/api/documents/search", {"question": "x", "context": wrong}, cookie)[0] == 400
        for name in card:
            assert call(server, "/api/documents/declare", card | {name: wrong}, cookie)[0] == 400


def test_an_unexpected_error_is_answered_without_its_detail(server, monkeypatch):
    def broken(*_):
        raise KeyError("private detail")
    monkeypatch.setattr(server.platform.store, "records", broken)
    status, _, body = call(server, "/api/records")
    assert status == 500 and "interne" in body["error"] and "private" not in str(body)
    assert call(server, "/api/health")[0] == 200


def test_a_visitor_never_reads_the_names_of_the_people_with_an_account(server, store):
    proposal = call(server, "/api/fleet/evaluate", {"vehicle": 7, "step": 10}, sign_in(server, "omar"))[2]["recorded_proposal"]
    decide(store, proposal, reason="Contrôle vu avec amina")
    report = call(server, "/api/fleet/report", {"evaluation": 1}, sign_in(server, "omar"))[2]["report"]
    for path in ("/api/decisions", "/api/records", f"/api/reports?id={report}"):
        assert "amina" in str(call(server, path, cookie=sign_in(server, "omar"))) or path == "/api/records"
        shown = call(server, path)[2]
        assert "omar" not in str(shown) and "Nom masqué" in str(shown), path
        assert "amina" not in str(shown), path  # Neither in the reason of the decision.


def test_a_report_names_its_records_and_its_model_in_words():
    assert [reports.record_name(code) for code in ("work_order:3", "resource:Foret 5 mm", "other:1")] == [
        "Ordre de travail nº 3", "Ressource Foret 5 mm", "other:1"]
    assert reports.algorithm("forest_physical") == "Forêt aléatoire, avec grandeurs physiques"
    assert reports.algorithm("boosting_balanced_raw") == "Boosting par histogrammes, classes équilibrées, mesures brutes" and reports.algorithm("test") == "test"
