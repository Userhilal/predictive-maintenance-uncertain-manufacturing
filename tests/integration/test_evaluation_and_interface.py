"""Evaluation helpers, document refusal, report text and the browser contract.

The numbers here are small hand-made fixtures. They check the arithmetic, not a model.
"""
import json
import re
import shutil
import subprocess

import numpy as np
import pytest

from dashboard import platform_api, server
from dashboard.platform_api import Platform
from src import registry, reports
from src.manufacturing import predict
from src.prediction.scania.curves import survival_curves
from src.prediction.scania.holdout_evaluation import dynamic_auc, grouped_nll, review_capacity
from src.prediction.scania.interval_calibration import _predict_base_hazards
from src.prediction.scania.survival import kaplan_meier
from src.rag import manufacturing
from src.rag.chunking import chunk_page
from src.store import Store

ASSETS = server.HERE
SCRIPTS = "\n".join((ASSETS / name).read_text(encoding="utf-8") for name in server.SCRIPTS)
PAGE = (ASSETS / "index.html").read_text(encoding="utf-8")


def test_review_capacity_keeps_censored_vehicles_in_the_workload():
    label = np.array([1, -1, 0, 1] + [0] * 96)
    row = review_capacity(label, -np.arange(100.0))[1]  # The two highest scores: one repair, one unknown.
    assert (row["vehicles_reviewed"], row["outcome_unknown"], row["repairs_found"], row["repairs_total"]) == (2, 1, 1, 2)
    assert row["capture"] == .5 and row["precision_known"] == 1


def test_dynamic_auc_and_grouped_likelihood_on_a_hand_computed_case():
    durations, events = np.array([1., 2., 5., 6.]), np.array([1, 1, 0, 0])
    censoring = kaplan_meier(durations, 1 - events)
    assert dynamic_auc(durations, events, np.array([4., 3., 2., 1.]), censoring, 3) == 1
    assert dynamic_auc(durations, events, np.array([1., 2., 3., 4.]), censoring, 3) == 0
    assert dynamic_auc(durations, events, np.ones(4), censoring, 3) == .5
    # An event in the first interval costs -log(1 - .8). A vehicle censored in the second costs -log(.8).
    curve = np.array([[.8, .5], [.8, .5]])
    expected = -(np.log(.2) + np.log(.8)) / 2
    assert grouped_nll(np.array([1., 3.]), np.array([1, 0]), curve, np.array([2., 4.])) == pytest.approx(expected)


def test_survival_curves_equal_the_validated_horizon_estimates():
    params = {"cox_baseline_times": np.array([1., 10., 30.]), "cox_baseline_cumulative_hazard": np.array([.01, .05, .2]),
              "cox_coefficients": np.array([.5, -.2]), "aft_shape": np.array([1.3]),
              "aft_log_scale_intercept": np.array([4.]), "aft_coefficients": np.array([-.3, .1])}
    matrix, steps = np.array([[1., 2.], [-1., .5]]), [6, 12, 24, 48]
    curves, hazards = survival_curves(matrix, params, [0, *steps]), _predict_base_hazards(matrix, params)
    for name, values in curves.items():
        assert np.all(values[:, 0] == 1) and np.all(np.diff(values) <= 0)
        assert values[:, 1:] == pytest.approx(np.exp(-np.asarray(hazards[name]).reshape(2, 4)))


# Documents
@pytest.fixture
def documents(monkeypatch, tmp_path):
    text = "Check motor bearings for wear. Clean ventilation openings to limit motor overheating."
    source = {"path": "guide.pdf", "content_sha256": "d" * 64, "page_count": 1, "title": "Guide",
              "source_reference": "https://example.org", "license": "test"}
    guide = {"scope": "Test", "modes": {"HDF": [{"role": "prevention", "statement": "Nettoyez.", "document": "guide.pdf",
                                                 "page": 1, "quote": "Clean ventilation openings"}], "RNF": []}}
    for name, value in (("SOURCES", {"documents": [source]}), ("GUIDANCE", guide)):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        monkeypatch.setattr(manufacturing, name, path)
    chunks = chunk_page(text, document_id=source["content_sha256"], page=1, title=source["title"],
                        source_reference=source["source_reference"],
                        metadata={"content_sha256": source["content_sha256"], "license": source["license"]})
    monkeypatch.setattr(manufacturing, "load_chunks", lambda _: (
        chunks, {"source_manifest_sha256": manufacturing.sha256_file(manufacturing.SOURCES)}))
    return manufacturing.ManufacturingDocuments


@pytest.mark.parametrize("question, status", [
    ("How do I check motor bearings for wear?", "EVIDENCE_ONLY"),
    ("surchauffe du moteur", "EVIDENCE_ONLY"),
    ("Quelles sont les causes de la surchauffe d'un moteur ?", "EVIDENCE_ONLY"),  # Refused until French sentences were read.
    ("Comment vérifier un roulement usé sur ce moteur ?", "EVIDENCE_ONLY"),
    ("Quelle est la durée de garantie d'un moteur ?", "INSUFFICIENT_EVIDENCE"),
    ("What is the capital of France?", "INSUFFICIENT_EVIDENCE"),
    ("What bearing wear does the X9000 allow?", "INSUFFICIENT_EVIDENCE"),
    ("motor warranty invoice deadline", "INSUFFICIENT_EVIDENCE"),
])
def test_questions_outside_the_documents_are_refused(documents, question, status):
    assert documents().query(question)["status"] == status


def test_guidance_needs_its_quotation_on_the_cited_page(documents):
    assert documents().recommend(["HDF", "RNF"])[1]["message"] == manufacturing.NO_RECOMMENDATION
    path = manufacturing.GUIDANCE
    path.write_text(path.read_text(encoding="utf-8").replace("Clean ventilation openings", "Replace the motor"), encoding="utf-8")
    with pytest.raises(ValueError, match="quotation not found"):
        documents()


def test_manufacturing_passage_cannot_claim_a_different_source(documents):
    chunks, _ = manufacturing.load_chunks(None)
    chunks[0]["source_reference"] = "https://example.invalid"
    with pytest.raises(ValueError, match="unapproved passage"):
        documents()


# Interface
def test_every_browser_call_and_element_exists():
    routes = platform_api.GET | platform_api.POST | {
        "/api/health", "/api/status", "/api/vision", "/api/vision/search", "/api/vision/preview", "/api/vision/upload",
        "/api/vision/analyze", "/api/ai4i", "/api/rag", "/api/scania/predict", "/api/decision/impact", "/api/groq/check"}
    called = {path.rstrip("/") for path in re.findall(r'"(/api/[a-z0-9/-]+)', SCRIPTS + PAGE)}
    assert called <= routes, called - routes
    present = set(re.findall(r'\bid="([^"]+)"', PAGE))
    wanted = set(re.findall(r'byId\("([^"]+)"\)', SCRIPTS))
    assert wanted <= present, wanted - present
    assert set(re.findall(r'href="#([a-z0-9-]+)"', PAGE)) <= present
    views = {f"{page}/{view}" for page, body in re.findall(r'<section id="([a-z]+)" class="page"(.*?)(?=<section id=|</main>)', PAGE, re.S)
             for views in re.findall(r'data-view="([^"]+)"', body) for view in views.split()}
    linked = set(re.findall(r'href="#([a-z]+/[a-z]+)"', PAGE)) | set(re.findall(r'"#((?:decisions|assistant|admin)/[a-z]+)"', SCRIPTS))
    assert 'detail === "new"' in SCRIPTS  # The address of an empty diagnosis is an action, not a view.
    assert linked and linked - {"diagnosis/new"} <= views, linked - views


def test_every_consent_box_has_the_checkbox_layout():
    """Found on a screen capture: the box of the agent was as large as a text field."""
    boxes = re.findall(r'<label([^>]*)>\s*<input[^>]*id="[a-z-]*(?:consent|cloud)"', PAGE)
    assert len(boxes) == 3 and all('class="check"' in label for label in boxes)


def test_every_import_between_browser_modules_exists():
    for name in server.SCRIPTS:
        text = (ASSETS / name).read_text(encoding="utf-8")
        for names, module in re.findall(r'import \{([^}]+)\} from "\./([a-z]+\.js)"', text):
            exported = set(re.findall(r"export (?:async )?(?:const|function|let) (\w+)", (ASSETS / module).read_text(encoding="utf-8")))
            assert {item.strip() for item in names.split(",")} <= exported, name
    shared = re.findall(r"export (?:async )?(?:const|function) (\w+)", (ASSETS / "core.js").read_text(encoding="utf-8"))
    for name in set(server.SCRIPTS) - {"core.js", "report.js"}:  # A missing import only fails when the line runs.
        text = (ASSETS / name).read_text(encoding="utf-8")
        for item in shared:
            if re.search(rf"(?<![.\w]){item}[(\[]", text):
                assert re.search(rf"(import \{{[^}}]*\b|const |function ){item}\b", text), (name, item)


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js to run the number parser of the page")
def test_a_typed_range_is_read_and_written_back(tmp_path):
    shutil.copy(ASSETS / "core.js", tmp_path / "core.mjs")
    (tmp_path / "check.mjs").write_text("""import {quantity, typed} from "./core.mjs";
const read = (text, scale) => { try { return quantity(text, "Durée", scale) } catch (error) { return error.message } };
console.log(JSON.stringify([read(""), read("1 500,5"), read("6 à 10"), read("6 à 7 à 10"), read("50", .01), read("abc"), read("-5"), read("10 à 6"),
  ...["1 500,5", "6 à 10", "6 à 7 à 10"].map(text => typed(quantity(text, "x"))), typed(null), typed(.35, 100)]));""", encoding="utf-8")
    out = subprocess.run(["node", "check.mjs"], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", check=True).stdout
    wrong = "Saisissez un nombre, ou un intervalle comme 6 à 10 : durée."
    assert json.loads(out) == [None, 1500.5, {"low": 6, "base": 8, "high": 10}, {"low": 6, "base": 7, "high": 10}, .5, wrong, wrong,
                               "Écrivez l'intervalle du plus petit au plus grand : durée.", "1500,5", "6 à 10", "6 à 7 à 10", "", "35"]


def test_dataset_names_stay_in_the_technical_area():
    operator = PAGE.split('id="admin"')[0] + "".join(
        (ASSETS / name).read_text(encoding="utf-8") for name in ("app.js", "diagnosis.js", "fleet.js", "decisions.js", "assistant.js", "agent.js", "journey.js", "reports.js",
                                                               "assessment.js", "planning.js", "library.js"))
    shown = re.sub(r'"(SCANIA|MANUFACTURING)"|/api/[a-z0-9/-]+|status\.\w+(\.\w+)*|/\*.*?\*/', "", operator, flags=re.S)
    assert not re.search(r"AI4I|SCANIA|Kaggle|Mendeley", shown)


def test_page_needs_nothing_the_security_policy_blocks():
    assert not re.search(r"<script(?![^>]*src=)|\son[a-z]+=|\sstyle=|(src|href)=\"http[^\"]*\.(js|css)", PAGE)


def test_every_guidance_role_has_a_label_in_the_page_and_the_report():
    assert set(manufacturing.ROLES) == set(reports.ROLES)
    assert all(f"{role}:" in SCRIPTS for role in manufacturing.ROLES)


def test_manufacturing_report_states_what_is_missing():
    record = dict.fromkeys(predict.LABELS) | {"product_type": "L", "torque_Nm": 40.5}
    diagnosis = {
        "record": record, "visual": None, "recommendations": manufacturing.unavailable(["HDF"]),
        "fusion": {"state": "INSUFFICIENT_EVIDENCE", "notes": [], "method": "Règles.", "human_inspection_recommended": True},
        "prediction": {"status": "INSUFFICIENT_INFORMATION", "reasons": ["Relevé manquant."], "score_semantics": "Score.",
                       "source": "AI4I", "model": "m", "run_id": "r", "package_sha256": "0" * 64, "modes": [
                           {"mode": "RNF", "name": "Défaillance aléatoire", "status": "UNSUPPORTED", "score": None,
                            "threshold": None, "limitation": "Aucun modèle.", "factors": []}]}}
    page = reports.html({"id": 1, "created": "2026-01-01T00:00:00", **reports.manufacturing(diagnosis)})
    for text in ("40,5 Nm", "Non fourni", "Aucune image fournie", "Non pris en charge", "aucune recommandation ne peut être vérifiée"):
        assert text in page


# Evaluation route
class Fleet:
    def __init__(self, digest):
        self.sha256 = digest


def test_evaluations_are_hidden_when_they_describe_another_package(tmp_path):
    recorded = json.loads((registry.ROOT / "docs/modeling/scania_holdout_evaluation.json").read_text(encoding="utf-8"))
    store = Store(tmp_path / "e.sqlite3")
    assert Platform(store).evaluations() == {"ai4i": None, "vision": None, "vision_validation": None, "vision_unseen": None, "scania": None,
                                            "documents": None, "documents_fr": None}
    assert Platform(store, fleet=Fleet("0" * 64)).evaluations()["scania"] is None
    assert Platform(store, fleet=Fleet(recorded["c1_package_sha256"])).evaluations()["scania"] == recorded
    assert recorded["c1_package_sha256"] == registry.entry("scania_c1")[1]
    assert recorded["official_test_opened"] is False and recorded["official_validation_opened"] is False
