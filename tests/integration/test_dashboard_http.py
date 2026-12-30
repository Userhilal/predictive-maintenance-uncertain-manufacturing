"""Exercise the dashboard HTTP entry points without private assets."""
import csv
import http.client
import json
import socket
import sqlite3
import subprocess
import sys
from threading import Thread

import pytest

from dashboard.platform_api import Platform
from dashboard.server import SCRIPTS, DashboardServer, load_platform
from src.integration.evidence import AI4I_FIELDS, PHOTO_INDEX, Evidence
from src.store import Store


@pytest.fixture
def server():
    with DashboardServer(0, Evidence()) as app:
        worker = Thread(target=app.serve_forever, daemon=True)
        worker.start()
        try:
            yield app
        finally:
            app.shutdown()
            worker.join()


def request(server, method, path, *, body=None, headers=None):
    connection = http.client.HTTPConnection(server.authority, timeout=5)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def test_serves_dashboard_and_local_assets(server):
    status, headers, body = request(server, "GET", "/")
    assert status == 200
    assert "Maintenance Lab".encode() in body and "Intelligence industrielle et maintenance prédictive".encode() in body
    assert headers["Cache-Control"] == "no-store"
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert request(server, "GET", "/app.css")[0] == 200
    for name in SCRIPTS:
        status, headers, _ = request(server, "GET", f"/{name}")
        assert status == 200 and "javascript" in headers["Content-Type"]
    assert request(server, "GET", "/logo.svg")[1]["Content-Type"].startswith("image/svg+xml")
    assert request(server, "GET", "/platform.js")[0] == 404
    assert request(server, "GET", "/data/raw/ai4i2020.csv")[0] == 404
    assert request(server, "GET", "/../README.md")[0] == 404


def test_exposes_source_specific_empty_states_and_real_catalog_metadata(server):
    status, _, body = request(server, "GET", "/api/status")
    assert status == 200
    data = json.loads(body)
    assert data["scania"]["status"] == "RELEASE_BLOCKED"
    assert data["rag"]["citations"] == []
    with PHOTO_INDEX.open(encoding="utf-8-sig", newline="") as stream:
        first = next(csv.DictReader(stream))
    status, _, body = request(server, "GET", "/api/vision?image_id=" + first["image_id"])
    assert status == 200
    assert json.loads(body)["original_reference"] == first["canonical_original_reference"]
    assert json.loads(body)["image_bytes_available"] is False
    assert request(server, "GET", "/api/vision?image_id=invalid")[0] == 400
    assert request(server, "GET", "/api/vision?image_id=" + "0" * 64)[0] == 404


def test_predict_reports_unavailable_and_validates_requests(server):
    headers = {"Content-Type": "application/json", "Origin": f"http://{server.authority}"}
    record = dict.fromkeys(AI4I_FIELDS, 1.0) | {"product_type": "L"}
    payload = json.dumps({"context_id": "ai4i:local-case", "record": record})
    status, _, body = request(server, "POST", "/api/ai4i", body=payload, headers=headers)
    assert status == 503
    assert json.loads(body)["status"] == "MODEL_PACKAGE_UNAVAILABLE"
    assert request(server, "POST", "/api/ai4i", body="{", headers=headers)[0] == 400
    invalid = json.dumps({"context_id": "ai4i:local-case", "record": record | {"torque_Nm": None}})
    assert request(server, "POST", "/api/ai4i", body=invalid, headers=headers)[0] == 400
    assert request(server, "POST", "/api/ai4i", body=payload)[0] == 415


def test_liveness_and_local_module_readiness_are_distinct(server):
    assert request(server, "GET", "/api/health")[0] == 200
    status, _, body = request(server, "GET", "/api/readiness")
    result = json.loads(body)
    assert status == 503 and result["status"] == "DEGRADED"
    assert set(result["unavailable"]) == set(result["modules"])


@pytest.mark.parametrize("headers", [
    {"Host": "other.example"}, {"Origin": "https://other.example"},
])
def test_rejects_foreign_host_and_browser_origin(server, headers):
    assert request(server, "GET", "/api/status", headers=headers)[0] == 403


def test_catalog_search_and_unconfigured_document_route(server):
    status, _, body = request(server, "GET", "/api/vision/search?q=wear")
    assert status == 200
    assert json.loads(body)["references"]
    headers = {"Content-Type": "application/json"}
    status, _, body = request(server, "POST", "/api/rag", body='{"question":"What are censoring labels?"}', headers=headers)
    assert status == 503
    assert "index documentaire de la flotte" in json.loads(body)["error"]


@pytest.mark.parametrize("consent, expected", [(None, False), (False, False), (True, True)])
def test_document_route_accepts_question_payload_and_preserves_refusal(server, consent, expected):
    class FixtureDocuments:
        def query(self, question, *, use_cloud):
            assert question == "Unsupported fixture question"
            assert use_cloud is expected
            return {"status": "INSUFFICIENT_EVIDENCE", "answer": "Software fixture", "evidence": [], "citations": []}

    server.documents = FixtureDocuments()
    payload = {"question": "Unsupported fixture question"}
    if consent is not None:
        payload["cloud_consent"] = consent
    status, _, body = request(server, "POST", "/api/rag",
                              body=json.dumps(payload),
                              headers={"Content-Type": "application/json"})
    assert status == 200
    assert json.loads(body)["status"] == "INSUFFICIENT_EVIDENCE"


def test_scania_route_preserves_case_namespace_and_availability(server):
    headers = {"Content-Type": "application/json"}
    path = "/api/scania/predict"
    status, _, _ = request(server, "POST", path, body='{"context_id":"scania:holdout-1"}', headers=headers)
    assert status == 503

    class FixtureResearch:
        def predict(self, context_id):
            if context_id != "scania:holdout-1":
                raise ValueError("Select one authenticated SCANIA internal-holdout context.")
            return {"context_id": context_id, "status": "RESEARCH_ONLY_RELEASE_BLOCKED"}

    server.scania = FixtureResearch()
    status, _, body = request(server, "POST", path, body='{"context_id":"scania:holdout-1"}', headers=headers)
    assert status == 200
    assert json.loads(body)["status"] == "RESEARCH_ONLY_RELEASE_BLOCKED"
    assert request(server, "POST", path, body='{"context_id":"ai4i:fixture"}', headers=headers)[0] == 400


def test_a_burst_of_connections_is_queued():
    # The server accepts nothing here, so every connection has to wait in its queue.
    server, clients = DashboardServer(0, None), []
    try:
        for _ in range(40):
            clients.append(socket.create_connection(server.server_address, timeout=5))
    finally:
        for client in clients:
            client.close()
        server.server_close()
    assert len(clients) == 40


def test_a_second_server_cannot_take_the_same_port():
    with DashboardServer(0, None) as first, pytest.raises(OSError):
        DashboardServer(first.server_address[1], None)


def test_malformed_requests_are_refused_without_an_internal_error(server, tmp_path):
    """Four requests found by sending random values to the running application on 2026-12-30."""
    server.platform = Platform(Store(tmp_path / "http.sqlite3"))
    headers = {"Content-Type": "application/json"}
    for path in ("/api/rag", "/api/login"):
        assert request(server, "POST", path, body="[" * 8000, headers=headers)[0] == 400
    status, _, body = request(server, "POST", "/api/login", body=json.dumps({"username": "\ud800", "password": "x"}), headers=headers)
    assert status == 400 and "caractère" in json.loads(body)["error"]
    assert request(server, "GET", "/reports/" + "9" * 20)[0] == 404


def test_an_internal_error_is_logged_with_its_place_and_without_what_was_typed(server, tmp_path, caplog, monkeypatch):
    server.platform = Platform(Store(tmp_path / "http.sqlite3"))
    monkeypatch.setattr(server.platform.store, "login", lambda *_: {}["texte privé"])
    status, _, body = request(server, "POST", "/api/login", body=json.dumps({"username": "a", "password": "b"}), headers={"Content-Type": "application/json"})
    assert status == 500 and "erreur interne" in json.loads(body)["error"]
    assert "KeyError" in caplog.text and "test_dashboard_http.py line" in caplog.text and "texte privé" not in caplog.text


def test_a_locked_database_is_said_and_an_unreadable_one_stops_the_start(server, tmp_path, monkeypatch):
    server.platform = Platform(Store(tmp_path / "http.sqlite3"))

    def locked(*_):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(server.platform.store, "login", locked)
    status, _, body = request(server, "POST", "/api/login", body=json.dumps({"username": "a", "password": "b"}), headers={"Content-Type": "application/json"})
    assert status == 503 and "occupée" in json.loads(body)["error"]
    broken = tmp_path / "broken.sqlite3"
    broken.write_bytes(b"not a database" * 300)
    with pytest.raises(SystemExit, match="n'a pas été modifiée"):
        load_platform(None, broken)
    assert broken.read_bytes() == b"not a database" * 300
    done = subprocess.run([sys.executable, "-m", "src.backup", "restore", str(broken), str(tmp_path / "new")], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 1 and "abîmé" in done.stderr and "Traceback" not in done.stderr
