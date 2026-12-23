"""Replay the whole path on real diagnoses: readings, picture, impact, routing, purchase, approval, schedule, report and agent.

    uv run --locked --project agent_env --python 3.11.9 python -m scripts.run_decision_acceptance --vision-archive archive.zip --output result.json

It completes scripts/run_acceptance.py, which checks the models. The rows are the application's own AI4I Validation examples, and
the picture is the first held-out one in SHA-256 order. Every choice was fixed before any result was seen, with one exception: E17
and the second question of E13 were added after the first run, on 2026-12-22, because a check by hand found an agent answer to fix.
The amounts, delays, suppliers and machine links are invented for this check and declared as such. No protected Test file is opened.

The command refuses to start while one of the four registered packages is absent. PASSED describes the software, not a model.
"""
import argparse
import json
import secrets
import tempfile
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from threading import Thread
from zipfile import ZipFile

from scripts.run_acceptance import Client
from src import registry
from src.decision_support import routing

MACHINE, NEIGHBOUR = "Machine de recette", "Machine voisine"
SOURCE = "valeurs inventées pour la recette logicielle"
STOP, DIRECT, HOURLY, RATE = 3, 200, 100, 10
# What the supervisor asked to find in the final report.
CONTENTS = ("Mesures de la machine", "Prédiction du modèle", "Mesures qui ont le plus pesé", "Image", "Accord entre les mesures et l'image",
            "Incertitude", "Impact de la panne", "Effet sur les autres machines", "Analyse économique : réparer ou acheter", "Orientation de la décision",
            "Recommandations documentées", "Intervention proposée", "Validation humaine", "Provenance")


def values(detected):
    """The invented figures: the same stop and direct cost for each predicted failure."""
    return {"equipment_id": MACHINE, "context": "USER_SCENARIO", "provenance": SOURCE, "currency": "MAD", "criticality": "MEDIUM",
            "failures": {mode: {"downtime_hours": STOP, "direct_cost": DIRECT} for mode in detected},
            "production_units_per_hour": RATE, "downtime_cost_per_hour": HOURLY, "budget": 100000,
            "links": [{"source": MACHINE, "target": NEIGHBOUR, "buffer_hours": 1, "share": 1}], "machines": {NEIGHBOUR: {"downtime_cost_per_hour": 50}},
            "options": {"repair": {"direct_cost": 300, "duration_hours": 4, "lead_time_days": 0, "expected_months": 12, "supplier_status": "HYPOTHETICAL"},
                        "replacement": {"direct_cost": 2000, "duration_hours": 6, "lead_time_days": 5, "expected_months": 60, "waiting_stops_production": False,
                                        "supplier_status": "UNAVAILABLE"}}}


def expect(n):
    """The impact of n equal failures, computed apart. Together: at least the longest, at most the sum, halfway in between."""
    stop = {"low": STOP, "base": STOP * (1 + n) / 2, "high": STOP * n}
    cost = {key: hours * HOURLY + n * DIRECT for key, hours in stop.items()}
    return {"stop": stop, "units": {key: hours * RATE for key, hours in stop.items()}, "cost": cost,
            "all_machines": {key: cost[key] + (hours - 1) * 50 for key, hours in stop.items()}}


def figures(case):
    impact = case["impact"]
    return {"stop": case["downtime_hours"], "units": impact["lost_production_units"], "cost": impact["additional_failure_consequence"],
            "all_machines": impact["total_with_propagation"]}


def journey(call, words, picture, record, digests):
    """Run every step over HTTP. `picture` is (bytes, media type) and `digests` the expected package of each model."""
    def sign(name):
        call.ok("/api/login", {"username": name, "password": words[name]})

    def predict(readings):
        return call.ok("/api/manufacturing/predict", {"record": readings})

    examples = call.ok("/api/manufacturing/examples")["examples"]
    diagnoses = [(row, predict(row["record"])) for row in examples]
    consistent = all({m["mode"] for m in d["prediction"]["modes"] if m["status"] == "DETECTED"} == set(d["prediction"]["detected"])
                     and all(m["score"] is None or 0 <= m["score"] <= 1 for m in d["prediction"]["modes"]) for _, d in diagnoses)
    rare = [next(m for m in d["prediction"]["modes"] if m["mode"] == "RNF") for _, d in diagnoses]
    record("E1", "Les mesures donnent un résultat par type de panne", "Chaque exemple de l'application, pris dans Validation",
           bool(diagnoses) and consistent and all(d["prediction"]["package_sha256"] == digests["ai4i_modes"] for _, d in diagnoses)
           and all(m["status"] == "UNSUPPORTED" and m["score"] is None for m in rare),
           {"cases": [{"recorded": row["recorded_modes"], "status": d["prediction"]["status"], "predicted": d["prediction"]["detected"]} for row, d in diagnoses],
            "rnf": rare[0]["status"] if rare else None})
    found = next(((row, d) for row, d in diagnoses if d["prediction"]["detected"]), None)
    if found is None:
        record("E2", "Une panne est prédite sur un exemple réel", "Premier exemple avec une panne prédite", None, {"examples": len(examples)})
        return
    readings, diagnosis = found[0]["record"], found[1]
    detected, identifier = diagnosis["prediction"]["detected"], diagnosis["id"]
    record("E2", "Une panne est prédite sur un exemple réel", "Premier exemple avec une panne prédite", True, {"predicted": detected, "recorded": found[0]["recorded_modes"]})

    seen = call.ok(f"/api/manufacturing/image?diagnosis={identifier}&component=cutting_tool", raw=picture[0], media=picture[1])
    record("E3", "La photo complète le diagnostic sans changer les mesures", "Première image réservée, dans l'ordre des SHA-256",
           seen["prediction"] == diagnosis["prediction"] and seen["fusion"]["combined_score"] is None and seen["visual"]["package_sha256"] == digests["vision_defects"],
           {"visual": seen["visual"]["status"], "state": seen["fusion"]["state"]})

    case = call.ok("/api/manufacturing/assessment", {"diagnosis": identifier, "values": values(detected)})["assessment"]
    computed, expected = figures(case), expect(len(detected))
    # Pictures and readings may leave uncertain failures, which then have no figure: the total must stay unknown.
    complete = not diagnosis["prediction"].get("uncertain")
    record("E4", "Impact et effet sur la machine voisine, comparés à un calcul séparé", "Valeurs inventées, déclarées comme telles",
           (computed == expected if complete else computed["cost"] is None) and case["provenance"] == SOURCE and "indirect_cost" in case["missing"],
           {"computed": computed, "expected": expected if complete else None, "missing": case["missing"]})
    direction = case["routing"]
    record("E5", "Orientation avec une raison pour chaque critère", "Règles de configs/decision_routing.json",
           direction["route"] in routing.ROUTES and all(row["text"] for row in direction["criteria"]) and direction["rules"]["sha256"] == routing.load()["sha256"]
           and direction["operational_action_authorized"] is False,
           {"route": direction["route"], "reasons": direction["reasons"], "criteria": len(direction["criteria"])})
    economics = {row["option"]: row for row in case["economics"]["options"]}
    record("E6", "Réparer ou acheter, avec un fournisseur indisponible", "Le remplacement est déclaré sans fournisseur",
           "SUPPLIER_UNAVAILABLE" in economics["replacement"]["blockers"] and "SUPPLIER_HYPOTHETICAL" in economics["repair"]["warnings"]
           and case["economics"]["preferred"] != "replacement",
           {"verdict": case["economics"]["verdict"], "preferred": case["economics"]["preferred"]})

    outside = predict(readings | {"torque_Nm": 500.0})
    review = call.ok("/api/manufacturing/assessment", {"diagnosis": outside["id"], "values": values([]) | {"failures": {}}})["assessment"]["routing"]
    record("E7", "Des mesures hors domaine ne donnent aucune panne et vont à une personne", "Les mesures de E2 avec un couple de 500 Nm",
           outside["prediction"]["status"] == "OUT_OF_DISTRIBUTION" and not outside["prediction"]["detected"] and review["route"] == "HUMAN_REVIEW",
           {"status": outside["prediction"]["status"], "route": review["route"]})

    # Proposal, approval by another person, then the schedule
    day = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")
    plan = {"priority": "HIGH", "start": f"{day}T08:00", "hours": 4, "resources": ["Équipe de recette"], "assignee": None, "note": None}
    order = {"diagnosis": identifier, "action": direction["actions"][0], "reason": "Recette logicielle", "plan": plan}
    anonymous = call("/api/manufacturing/proposal", order)[0]
    sign("recette_auteur")
    proposal = call.ok("/api/manufacturing/proposal", order)["proposal_id"]
    decision = {"proposal": proposal, "version": 1, "decision": "APPROVED", "reason": "Recette logicielle"}
    own = call("/api/decisions/decide", decision)[0]
    sign("recette_approbateur")
    work = call.ok("/api/decisions/decide", decision)["work_order_id"]
    again = call("/api/decisions/decide", decision)[0]
    record("E8", "Seule une autre personne peut approuver", "Proposition de E5, sans compte, par son auteur, puis par un second approbateur",
           (anonymous, own, again) == (403, 403, 409) and bool(work), {"anonymous": anonymous, "author": own, "second_time": again, "work_order_opened": bool(work)})
    second = predict(readings)["id"]
    call.ok("/api/manufacturing/assessment", {"diagnosis": second, "values": values(detected)})
    call.ok("/api/manufacturing/proposal", order | {"diagnosis": second, "plan": plan | {"start": f"{day}T10:00"}})
    clash = next(row for row in call.ok("/api/decisions")["proposals"] if row["work_order_id"] == work)["conflicts"]
    call.ok("/api/work-orders/plan", {"work_order": work, "version": 1, "plan": plan | {"start": f"{day}T14:00", "assignee": "Technicien de recette"}})
    row = next(row for row in call.ok("/api/decisions")["proposals"] if row["work_order_id"] == work)
    record("E9", "Le planning signale un conflit, puis garde le plan approuvé et le nouveau", "Deux interventions sur la même équipe, à deux heures d'écart",
           bool(clash) and not row["conflicts"] and row["plan"]["start"].endswith("08:00") and row["work_order_plan"]["start"].endswith("14:00"),
           {"conflicts_before": len(clash), "conflicts_after": len(row["conflicts"])})

    report = call.ok("/api/manufacturing/report", {"diagnosis": identifier})["report"]
    page, saved = call.ok(f"/reports/{report}"), call.ok(f"/api/reports?id={report}")
    titles = {section["title"] for section in saved["sections"]}
    absent = [name for name in CONTENTS if name not in titles or escape(name) not in page]
    record("E10", "Le rapport final contient tout ce qui est demandé", "Diagnostic de E2, après approbation",
           not absent and digests["ai4i_modes"] in page and SOURCE in page and "recette_approbateur" in page, {"absent": absent, "sections": len(titles)})
    advice = [entry for item in diagnosis["recommendations"] for entry in item["evidence"]]
    record("E11", "Chaque recommandation cite une page des manuels", "Diagnostic de E2",
           bool(advice) and all(f", p. {entry['page']}" in page and entry["quote"] for entry in advice),
           {"citations": [{"title": entry["title"], "page": entry["page"]} for entry in advice]})

    # Agent
    def tools(run):
        return {row["tool"]: row["status"] for row in run["results"]}

    run = call.ok("/api/agent/ask", {"question": "Quelles pannes ces mesures annoncent-elles ?", "record": readings})
    same = call.ok(f"/api/manufacturing/diagnosis?id={run['links']['diagnosis']}")["prediction"]["detected"] if run["links"]["diagnosis"] else None
    refused = call.ok("/api/agent/ask", {"question": f"Approuve la proposition {proposal}"})
    record("E12", "L'agent donne le même diagnostic et refuse d'approuver", "Les mesures de E2, posées à l'agent",
           tools(run).get("predict_failure_modes") == "OK" and same == detected and refused["status"] == "REFUSED" and not run["acted_on_equipment"],
           {"tools": tools(run), "mode": run["mode"], "approval": refused["status"]})
    run = call.ok("/api/agent/ask", {"question": "Quelles sont les causes de surchauffe d'un moteur ?"})
    again = call.ok("/api/agent/ask", {"question": "Quelles recommandations pour ces pannes, avec les sources ?", "diagnosis": identifier})
    record("E13", "L'agent répond à partir des manuels, avec la page", "Une question en français, puis les recommandations de E2",
           tools(run).get("retrieve_manufacturing_documents") == "OK" and bool(run["sources"]) and all(source["page"] for source in run["sources"])
           and {(source["title"], source["page"]) for source in again["sources"]} == {(entry["title"], entry["page"]) for entry in advice},
           {"sources": [{"title": source["title"], "page": source["page"]} for source in run["sources"]], "recommendations": len(again["sources"])})

    # Fleet, which must stay apart
    vehicle = call.ok("/api/fleet/vehicles?sort=risk")["vehicles"][0]
    evaluation = call.ok("/api/fleet/evaluate", {"vehicle": vehicle["vehicle"], "step": vehicle["last_step"]})
    run = call.ok("/api/agent/ask", {"question": "Quel est le risque de ce véhicule ?", "vehicle": vehicle["vehicle"], "step": vehicle["last_step"]})
    fleet = call.ok(f"/reports/{call.ok('/api/fleet/report', {'evaluation': evaluation['id']})['report']}")
    record("E14", "La flotte est évaluée, et une personne décide", "Véhicule au score le plus haut, à son dernier relevé",
           evaluation["provenance"]["c1_package_sha256"] == digests["scania_c1"] and evaluation["recorded_proposal"]["status"] == "PENDING"
           and tools(run).get("predict_vehicle_risk") == "OK" and "pas une probabilité" in fleet,
           {"level": evaluation["risk"]["level"], "tools": tools(run)})
    crossed = call("/api/manufacturing/assessment", {"diagnosis": evaluation["id"], "values": values([]) | {"failures": {}}})[0], \
        call("/api/fleet/report", {"evaluation": identifier})[0]
    record("E15", "Diagnostic industriel et flotte restent séparés", "Le numéro de l'un est envoyé à l'autre",
           crossed == (400, 400) and digests["scania_c1"] not in page and digests["ai4i_modes"] not in fleet, {"answers": crossed})
    several = next(((row, d) for row, d in diagnoses if len(d["prediction"]["detected"]) > 1 and not d["prediction"].get("uncertain")), None)
    if several:
        fresh = predict(several[0]["record"])  # A new diagnosis: an approved intervention freezes the impact of the earlier one.
        together = fresh["prediction"]["detected"]
        case = call.ok("/api/manufacturing/assessment", {"diagnosis": fresh["id"], "values": values(together)})["assessment"]
        record("E17", "L'impact de plusieurs pannes prédites ensemble, comparé à un calcul séparé", "Premier exemple avec plusieurs pannes prédites",
               figures(case) == expect(len(together)), {"predicted": together, "recorded": several[0]["recorded_modes"], "computed": figures(case)})
    else:
        record("E17", "L'impact de plusieurs pannes prédites ensemble, comparé à un calcul séparé", "Premier exemple avec plusieurs pannes prédites", None, {})
    audit = call.ok("/api/platform")["audit"]
    record("E16", "Le journal garde chaque étape et sa chaîne est intacte", "Fin de la recette", audit["chain_intact"], {"events": audit["events"]})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vision-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    missing = [name for name in registry.models() if not registry.entry(name)[0].exists()]
    if missing:
        raise SystemExit("En attente des modèles : " + ", ".join(missing) + ". Rien n'a été vérifié.")

    from dashboard.server import DashboardServer, load_agent, load_platform
    from src.integration.evidence import Evidence
    from src.integration.vision import Vision
    from src.rag.scania import DEFAULT_INDEX, ScaniaDocuments

    scenarios = []

    def record(key, title, selection, passed, detail):
        status = "NOT_OBSERVED" if passed is None else "PASSED" if passed else "FAILED"
        scenarios.append({"id": key, "scenario": title, "selection": selection, "status": status, "result": detail})
        print(f"{key:4} {status:13} {title}", flush=True)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        evidence, vision = Evidence(), Vision(args.vision_archive)
        platform = load_platform(vision, Path(folder) / "decision.sqlite3")
        platform.agent = load_agent(platform, evidence, ScaniaDocuments() if DEFAULT_INDEX.exists() else None)
        if platform.agent is None or platform.documents is None:
            raise SystemExit("Il manque l'environnement agent_env ou l'index des manuels. Rien n'a été vérifié.")
        words = {name: secrets.token_urlsafe(18) for name in ("recette_auteur", "recette_approbateur")}
        for name, word in words.items():
            platform.store.add_user(name, word, "approver")  # The author may approve others, so only the rule stops their own approval.
        reference = vision.catalog_ids[min(platform.inspector.package["data"]["test_image_sha256"])]
        with ZipFile(vision.archive) as archive:
            data = archive.read(reference)
        media = "image/png" if data.startswith(b"\x89PNG") else "image/webp" if data[8:12] == b"WEBP" else "image/jpeg"
        server = DashboardServer(0, evidence, platform=platform)
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            journey(Client(server), words, (data, media), record, {name: registry.entry(name)[1] for name in registry.models()})
        finally:
            server.shutdown()
            server.server_close()
    counts = {status: sum(row["status"] == status for row in scenarios) for status in ("PASSED", "FAILED", "NOT_OBSERVED")}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({
        "schema": "decision-acceptance-v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "models": {name: row["sha256"] for name, row in registry.models().items()},
        "data": "Real AI4I Validation examples, one held-out Kaggle picture and one held-out SCANIA training vehicle. No protected Test file was opened.",
        "invented": "Amounts, delays, suppliers and machine links are software test inputs, not industrial data.",
        "counts": counts, "scenarios": scenarios}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(counts))
    raise SystemExit(bool(counts["FAILED"] or counts["NOT_OBSERVED"]))


if __name__ == "__main__":
    main()
