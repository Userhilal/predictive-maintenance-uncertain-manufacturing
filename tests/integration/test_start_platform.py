"""Software-only launcher failure checks; real readiness is recorded separately."""
import socket
import time
from types import SimpleNamespace

import pytest

from scripts import start_platform as launcher


def test_occupied_port_is_preserved():
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1", 0))
        occupied.listen()
        port = occupied.getsockname()[1]
        with pytest.raises(ValueError, match="occupé"):
            launcher.available_ports([port])
        assert occupied.getsockname()[1] == port


def test_shared_service_port_is_rejected():
    with pytest.raises(ValueError, match="différents"):
        launcher.available_ports([8765, 8765])


def test_stopped_child_is_not_treated_as_a_ready_service(monkeypatch):
    monkeypatch.setattr(launcher, "urlopen", lambda *a, **k: pytest.fail("No HTTP request after child exit"))
    with pytest.raises(RuntimeError, match="code 7"):
        launcher.wait_ready(SimpleNamespace(poll=lambda: 7, returncode=7), "http://fixture", time.monotonic() + 1)


def test_no_response_at_deadline_is_an_explicit_failure():
    with pytest.raises(RuntimeError, match="délai"):
        launcher.wait_ready(SimpleNamespace(poll=lambda: None), "http://fixture", time.monotonic() - 1)


def test_missing_tracking_store_never_starts_or_installs_services(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="Historique MLflow absent"):
        launcher.commands(8765, 5000, tmp_path / "images.zip", tmp_path / "records.sqlite3")


def test_local_model_configuration_is_rejected_before_launch(monkeypatch):
    monkeypatch.setenv("AGENT_LLM_MODEL", "software-fixture-not-a-model")
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda *a, **k: pytest.fail("No model may be started"))
    with pytest.raises(ValueError, match="aucun LLM génératif local"):
        launcher.main(["--check"])
