"""The acceptance recipe itself, before the real models arrive.

SIMULATED: the models are the hand-written stand-ins of test_agent.py. A pass here says that the recipe runs and can fail.
It says nothing about the real models, and it writes no acceptance record.
"""
import io
from threading import Thread

import pytest

pytest.importorskip("langgraph", reason="needs agent_env: uv sync --locked --project agent_env --group dev")

from PIL import Image  # noqa: E402

from dashboard.platform_api import Platform  # noqa: E402
from dashboard.server import DashboardServer  # noqa: E402
from scripts import run_decision_acceptance as recipe  # noqa: E402
from scripts.run_acceptance import Client  # noqa: E402
from src import registry  # noqa: E402
from src.agent.service import Agent  # noqa: E402
from src.integration.evidence import Evidence  # noqa: E402

from test_agent import PASSWORD, RECORD, Manuals, Modes, Vehicles, store  # noqa: E402, F401

DIGESTS = {"ai4i_modes": Modes.sha256, "vision_defects": "v" * 64, "scania_c1": Vehicles.sha256}


class Bench(Modes):
    """SIMULATED. Reports the given failures above 50 Nm, nothing below, and refuses a torque outside its range."""

    def predict(self, record):
        if record["torque_Nm"] > 100:
            return Modes(self.detected, status="OUT_OF_DISTRIBUTION").predict(record)
        return super().predict(record) if record["torque_Nm"] > 50 else Modes().predict(record)


class Inspector:
    """SIMULATED."""
    package = {"data": {"test_image_sha256": []}}

    def inspect(self, image):
        return {"status": "VISIBLE_ANOMALY", "label": "Crack", "message": "Anomalie visible.", "anomaly_score": .9, "limitation": "Test",
                "source": "SIMULATED", "package_sha256": DIGESTS["vision_defects"]}


class Fleet(Vehicles):
    """SIMULATED."""

    def vehicles(self, text="", *, offset=0, by_risk=False):
        return {"vehicles": [{"vehicle": 7, "last_step": 10.0}], "total": 1}


def replay(store, detected=("OSF", "HDF"), change=None):  # noqa: F811
    examples = [{"label": "SIMULATED", "udi": i, "recorded_modes": [], "record": RECORD | {"torque_Nm": torque}} for i, torque in enumerate((40.0, 60.0))]
    platform = Platform(store, modes=Bench(detected), inspector=Inspector(), documents=Manuals(), fleet=Fleet(), examples=examples)
    platform.agent = Agent(platform)
    if change:
        change(platform)
    words = {name: PASSWORD for name in ("recette_auteur", "recette_approbateur")}
    for name in words:
        store.add_user(name, PASSWORD, "approver")
    stream, rows = io.BytesIO(), {}
    Image.effect_noise((320, 240), 60).convert("RGB").save(stream, "PNG")
    server = DashboardServer(0, Evidence(), platform=platform)
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        recipe.journey(Client(server), words, (stream.getvalue(), "image/png"), lambda key, title, rule, passed, detail: rows.update({key: (passed, detail)}), DIGESTS)
    finally:
        server.shutdown()
        server.server_close()
    return rows


@pytest.mark.parametrize("detected", [("OSF",), ("OSF", "HDF", "PWF")])
def test_every_step_of_the_recipe_runs_on_simulated_services(store, detected):  # noqa: F811
    rows = replay(store, detected)
    assert sorted(rows, key=lambda key: int(key[1:])) == [f"E{i}" for i in range(1, 18)]
    # With a single failure, the step on several failures is not observed. That is not a pass.
    assert {key: result for key, result in rows.items() if not result[0]} == ({} if len(detected) > 1 else {"E17": (None, {})})


def test_the_recipe_fails_when_a_model_is_not_the_registered_one(store, monkeypatch):  # noqa: F811
    monkeypatch.setitem(DIGESTS, "ai4i_modes", "x" * 64)
    rows = replay(store)
    assert not rows["E1"][0] and not rows["E10"][0]


def test_the_recipe_fails_when_a_person_can_approve_their_own_proposal(store):  # noqa: F811
    def broken(platform):
        decide = store.decide
        platform.store.decide = lambda proposal, version, decision, reason, user, model: decide(
            proposal, version, decision, reason, {"username": "amina", "role": "approver"}, model)
    with pytest.raises(RuntimeError, match="409"):  # The second approver finds the proposal already decided.
        replay(store, change=broken)


def test_a_failure_that_never_occurs_is_not_a_pass(store):  # noqa: F811
    rows = replay(store, detected=())
    assert rows["E2"][0] is None and "E4" not in rows


def test_the_recipe_refuses_to_start_without_the_packages(monkeypatch, tmp_path):
    monkeypatch.setattr(registry, "entry", lambda name: (tmp_path / name, "x" * 64))
    monkeypatch.setattr("sys.argv", ["run", "--vision-archive", "none.zip", "--output", str(tmp_path / "result.json")])
    with pytest.raises(SystemExit, match="En attente des modèles"):
        recipe.main()
    assert not (tmp_path / "result.json").exists()
