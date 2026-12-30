"""The saved key: encrypted on disk, given to the application only, never shown. The key used here is invented."""
import os
import types

import pytest

from scripts import configure_groq, start_platform
from src import groq_settings

KEY = "gsk_" + "software0fixture" * 3
windows = pytest.mark.skipif(os.name != "nt", reason="Windows encrypts the key")


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(groq_settings, "FILE", tmp_path / "profile/groq.json")
    for name in [name for name in os.environ if name.startswith("GROQ_")]:
        monkeypatch.delenv(name)


@windows
def test_key_is_encrypted_on_disk_and_given_to_the_application_only(monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda text: "oui")
    monkeypatch.setattr(configure_groq, "getpass", lambda text: "\x16" + KEY + " ")
    monkeypatch.setattr(configure_groq.GroqClient, "models", lambda self: {"openai/gpt-oss-20b", "openai/gpt-oss-120b", "other"})
    configure_groq.main([])
    assert KEY not in groq_settings.FILE.read_text(encoding="utf-8") and KEY.encode().hex() not in groq_settings.FILE.read_text(encoding="utf-8")
    values, note = start_platform.groq_environment(True)
    assert values["GROQ_API_KEY"] == KEY and values["GROQ_TEXT_MODEL"] == "openai/gpt-oss-20b" and values["GROQ_VISION_MODEL"] == ""
    assert start_platform.groq_environment(False)[0] == {}
    configure_groq.main(["--status"])
    assert KEY not in capsys.readouterr().out + note
    groq_settings.FILE.write_text(groq_settings.FILE.read_text(encoding="utf-8").replace('dpapi": "', 'dpapi": "00'), encoding="utf-8")
    values, note = start_platform.groq_environment(True)
    assert values == {} and "Configurez-la de nouveau" in note  # The platform still starts, without Groq.
    configure_groq.main(["--remove"])
    assert groq_settings.environment() == {}


def test_nothing_is_sent_without_the_free_plan_or_with_a_wrong_key(monkeypatch):
    monkeypatch.setattr(configure_groq.GroqClient, "models", lambda self: pytest.fail("No request expected"))
    monkeypatch.setattr(configure_groq, "getpass", lambda text: "my password")
    monkeypatch.setattr("builtins.input", lambda text: "non")
    with pytest.raises(ValueError, match="plan gratuit"):
        configure_groq.main([])
    monkeypatch.setattr("builtins.input", lambda text: "OUI")
    with pytest.raises(ValueError, match="ne ressemble pas"):
        configure_groq.main([])
    assert not groq_settings.FILE.exists()


def test_mlflow_process_never_receives_the_key(tmp_path, monkeypatch):
    started = []

    class Child:
        pid, returncode = 1, 0

        def __init__(self, command, env, **options):
            started.append(env)

        def poll(self):
            return 0

    monkeypatch.setenv("GROQ_API_KEY", KEY)
    monkeypatch.setattr(start_platform, "ROOT", tmp_path)
    monkeypatch.setattr(start_platform, "subprocess", types.SimpleNamespace(Popen=Child, CREATE_NEW_PROCESS_GROUP=0, TimeoutExpired=TimeoutError))
    monkeypatch.setattr(start_platform, "application", lambda args: ["application"])
    monkeypatch.setattr(start_platform, "tracking", lambda port: (["mlflow"], None))
    monkeypatch.setattr(start_platform, "available_ports", lambda ports: None)
    with pytest.raises(RuntimeError):
        start_platform.main(["--check"])
    application, mlflow = started
    assert application["GROQ_API_KEY"] == KEY and not [name for name in mlflow if name.startswith("GROQ_")]
