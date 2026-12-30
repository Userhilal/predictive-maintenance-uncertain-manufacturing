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


def installed(root, *folders):
    """Empty files at the place of the interpreters. They are looked up, never run."""
    for folder in folders:
        python = root / folder / ".venv" / ("Scripts/python.exe" if launcher.os.name == "nt" else "bin/python")
        python.parent.mkdir(parents=True)
        python.touch()


def test_missing_tracking_store_starts_the_application_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "ROOT", tmp_path)
    assert launcher.tracking(5000) == (None, "environnement mlops_env absent")
    installed(tmp_path, "mlops_env")
    command, reason = launcher.tracking(5000)
    assert command is None and "-ImportOnly" in reason


def test_wrong_inputs_stop_before_any_process(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "ROOT", tmp_path)
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda *a, **k: pytest.fail("No service may be started"))
    port = str(next(free_port()))
    with pytest.raises(ValueError, match="agent_env"):
        launcher.main(["--check", "--no-mlflow", "--port", port])
    installed(tmp_path, "agent_env")
    with pytest.raises(ValueError, match="introuvable"):
        launcher.main(["--check", "--no-mlflow", "--port", port, "--vision-archive", str(tmp_path / "absent.zip")])
    with pytest.raises(ValueError, match="empreinte"):
        launcher.main(["--check", "--no-mlflow", "--port", port, "--ai4i-package", str(tmp_path)])


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    yield port


def test_two_starts_at_the_same_instant_keep_their_own_logs(tmp_path):
    """Seen on 2026-12-30: the second start stopped with « Impossible de créer un fichier déjà existant »."""
    moment = launcher.datetime(2026, 12, 30, 20, 35, tzinfo=launcher.timezone.utc)
    folders = [launcher.log_folder(tmp_path / "runtime", moment) for _ in range(3)]
    assert len(set(folders)) == 3 and all(folder.is_dir() for folder in folders)
