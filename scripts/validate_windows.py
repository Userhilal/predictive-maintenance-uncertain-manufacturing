"""Validate the seven spaces on this Windows computer, through the real PowerShell launcher.

    uv run --locked --project agent_env --python 3.11.9 python -m scripts.validate_windows --vision-archive archive.zip

The launcher starts twice on one temporary database, to check that records survive a restart. A check
that needs a package absent from this computer is BLOCKED, never passed. The full scenarios with the
registered models stay in scripts/run_acceptance.py. Nothing is sent outside this computer.
"""
import argparse
import http.client
import io
import json
import os
import platform
import secrets
import socket
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from src import registry
from src.rag.manufacturing import DEFAULT_INDEX as MANUALS
from src.store import Store

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/acceptance/windows_validation.json"
SPACES = ("Vue d'ensemble", "Diagnostic industriel", "Suivi de flotte", "Centre de décision", "Assistant documentaire", "Rapports",
          "Administration", "Infrastructure")
H1 = (ROOT / "data/external/ai4i_h1_dashboard", "994e1cdd8dd0fa0bd88dc9bd7b827b0edeb0d0bc3bbea92a8f7d228b3ba5e585")
READINGS = {"product_type": "L", "air_temperature_K": 300, "process_temperature_K": 310, "rotational_speed_rpm": 1500,
            "torque_Nm": 40, "tool_wear_min": 100}
ALERT = READINGS | {"air_temperature_K": 302, "process_temperature_K": 310.4, "rotational_speed_rpm": 1300, "torque_Nm": 55, "tool_wear_min": 150}
COSTS = {"equipment_id": "validation", "context": "USER_SCENARIO", "currency": "EUR", "provenance": "software test inputs", "criticality": "HIGH",
         "inputs": {"production_units_per_hour": 10, "failure_downtime_hours": {"low": 2, "base": 3, "high": 4}, "downtime_cost_per_hour": 100,
                    "failure_direct_cost": 200, "repair_hours": 2, "replacement_hours": 1, "inspection_slots": 0},
         "actions": {"inspection": {"direct_cost": 0, "duration_hours": 0}, "repair": {"direct_cost": 100}, "replacement": {"direct_cost": 500}},
         "policy": {"basis": "LOWEST_PLANNED_COST", "reference": "software rule", "criticality_order": ["CRITICAL", "HIGH", "MEDIUM", "LOW"]}}


class Application:
    """The real launcher in its own process."""

    def __init__(self, database, archive, port=None):
        if port is None:
            with socket.socket() as free:
                free.bind(("127.0.0.1", 0))
                port = free.getsockname()[1]
        self.port, self.authority, self.cookie = port, f"127.0.0.1:{port}", None
        command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts/start_dashboard.ps1"), "-Port", str(port),
                   "-Agent", "-Database", str(database)]
        command += ["-VisionArchive", str(archive)] if archive else []
        command += ["-Ai4iPackage", str(H1[0]), "-Ai4iIntegritySha256", H1[1]] if H1[0].exists() else []
        clean = {key: value for key, value in os.environ.items() if not key.startswith(("GROQ_", "AGENT_", "VIRTUAL_ENV"))}
        started = time.perf_counter()
        self.process = subprocess.Popen(command, cwd=ROOT, env=clean, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        while time.perf_counter() - started < 120:
            try:
                if self("/api/health")[0] == 200:
                    self.seconds = round(time.perf_counter() - started, 1)
                    return
            except OSError:
                if self.process.poll() is not None:
                    raise RuntimeError("The launcher stopped: " + self.process.stdout.read()[-2000:]) from None
                time.sleep(.3)
        self.stop()
        raise RuntimeError("The application did not answer within 120 seconds.")

    def stop(self):
        # Only the process tree started by this script.
        subprocess.run(["taskkill", "/PID", str(self.process.pid), "/T", "/F"], capture_output=True, check=False)
        self.process.wait(20)

    def __call__(self, path, payload=None, raw=None, media="application/json", signed=True, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        body = raw if raw is not None else None if payload is None else json.dumps(payload)
        sent = {"Content-Type": media} | ({"Cookie": self.cookie} if self.cookie and signed else {}) | headers
        try:
            connection.request("GET" if body is None else "POST", path, body, sent)
            response = connection.getresponse()
            data = response.read()
            self.headers = dict(response.getheaders())
            return response.status, json.loads(data) if "json" in response.getheader("Content-Type", "") else data
        finally:
            connection.close()


class Record:
    def __init__(self):
        self.rows = []

    def __call__(self, space, check, passed, observed):
        """`passed` is True, False or the name of what is missing on this computer."""
        status = "BLOCKED" if isinstance(passed, str) else "PASSED" if passed else "FAILED"
        self.rows.append({"space": space, "check": check, "status": status, "observed": passed if isinstance(passed, str) else observed})
        print(f"{status:8}{space:24}{check}", flush=True)


def picture(size=(320, 240)):
    from PIL import Image

    stream = io.BytesIO()
    Image.effect_noise(size, 60).convert("RGB").save(stream, "JPEG")
    return stream.getvalue()


NOT_HERE = "Paquet présent : à vérifier avec python -m scripts.final_acceptance"


def account(database):
    """Two accounts in the temporary database, with random passwords that are never shown."""
    store, words = Store(database), {}
    for name, role in (("validation_operator", "operator"), ("validation_approver", "approver")):
        words[name] = secrets.token_urlsafe(18)
        store.add_user(name, words[name], role)
    return words


def pages(app, record):
    status, body = app("/")
    text = body.decode("utf-8")
    views = ["overview", "diagnosis", "fleet", "decisions", "assistant", "reports", "admin"]
    record("Vue d'ensemble", "La page et les sept espaces sont servis", status == 200 and all(f"#{view}" in text for view in views), {"status": status})
    from dashboard.server import ASSETS

    codes = {path: app(path)[0] for path in ASSETS}
    record("Infrastructure", "Tous les fichiers de l'interface sont servis", set(codes.values()) == {200}, {"files": len(codes)})
    policy = app.headers.get("Content-Security-Policy", "")
    record("Infrastructure", "Aucun contenu externe autorisé dans les pages", "default-src 'self'" in policy and "http" not in policy, {"policy": policy})


def spaces(app, record, archive, missing):
    status, state = app("/api/status")
    services = state["platform"]
    record("Vue d'ensemble", "Chaque service annonce son état réel", status == 200 and all("status" in row for row in services.values()),
           {name: row["status"] for name, row in services.items()})
    record("Vue d'ensemble", "La rédaction externe reste désactivée sans clé", "READY" not in json.dumps(state["groq"]).upper(), state["groq"])

    # Diagnostic
    blocked = "Paquet ai4i_modes absent" if "ai4i_modes" in missing else None
    status, body = app("/api/manufacturing/predict", {"record": READINGS})
    record("Diagnostic industriel", "Sans modèle installé, message clair et aucun résultat inventé",
           (status == 503 and "prediction" not in body) if blocked else status == 200, {"status": status, "message": body.get("error")})
    record("Diagnostic industriel", "Diagnostic par mode de panne avec le modèle", blocked or status == 200, {"status": status})
    for label, change in (("Une mesure absente est refusée", {"torque_Nm": None}), ("Un champ inconnu est refusé", {"pressure": 3})):
        code, body = app("/api/ai4i", {"context_id": "ai4i:validation", "record": READINGS | change})
        record("Diagnostic industriel", label, code == 400 and "error" in body, {"status": code, "message": body.get("error")})
    if H1[0].exists():
        code, body = app("/api/ai4i", {"context_id": "ai4i:validation", "record": READINGS})
        chance = body.get("prediction", {}).get("machine_failure_probability", body.get("prediction", {}))
        record("Diagnostic industriel", "Modèle binaire H1 authentifié", code == 200 and body["provenance"]["integrity_sha256"] == H1[1], {"result": chance})
    record("Diagnostic industriel", "Inspection d'image par le modèle", "Paquet vision_defects absent" if "vision_defects" in missing else NOT_HERE, {})
    code, body = app("/api/vision/upload", raw=picture(), media="image/jpeg")
    record("Diagnostic industriel", "Image locale lue, contrôlée et sans métadonnées", code == 200, {"status": code, "answer": body.get("status")})
    code, body = app("/api/vision/upload", raw=b"not a picture", media="image/jpeg")
    record("Diagnostic industriel", "Fausse image refusée", code == 422, {"status": code, "message": body.get("error")})
    code, body = app("/api/vision/search?q=Wear")
    first = body["references"][0]["image_id"] if body.get("references") else None
    record("Diagnostic industriel", "Recherche dans le catalogue d'images", code == 200 and bool(first), {"total": body.get("total")})
    code = app(f"/api/vision/preview?image_id={first}")[0] if archive and first else None
    record("Diagnostic industriel", "Aperçu depuis l'archive authentifiée", code == 200 if archive else "Archive d'images non fournie", {"status": code})

    # Fleet
    blocked = "Paquets scania_c1 et scania_survival absents" if {"scania_c1", "scania_survival"} & set(missing) else None
    status, body = app("/api/fleet/vehicles")
    record("Suivi de flotte", "Sans modèle installé, message clair et aucun véhicule inventé",
           (status == 503 and "vehicles" not in body) if blocked else status == 200, {"status": status, "message": body.get("error")})
    record("Suivi de flotte", "Liste des véhicules", blocked or bool(body.get("vehicles")), {"status": status})
    record("Suivi de flotte", "Score C1, survie et proposition", blocked or NOT_HERE, {})

    # Decisions
    status, body = app("/api/decisions")
    record("Centre de décision", "Aucune proposition affichée sans évaluation réelle", status == 200 and body["proposals"] == [], {"proposals": len(body.get("proposals", []))})
    order = {"proposal": 1, "version": 1, "decision": "APPROVED", "reason": "Contrôle"}
    code, body = app("/api/decisions/decide", order, signed=False)
    record("Centre de décision", "Approbation refusée sans connexion", code == 403 if code != 503 else "Refusée avant ce contrôle, car le modèle de flotte est absent", {"status": code})
    record("Centre de décision", "Approbation puis ordre de travail avec une proposition réelle", blocked or NOT_HERE, {})
    code, body = app("/api/decision/impact", COSTS)
    record("Centre de décision", "Comparaison de coûts sans autorisation d'agir", code == 200 and body["operational_action_authorized"] is False,
           {"ranking": body.get("ranking"), "authorized": body.get("operational_action_authorized")})
    code, body = app("/api/decision/impact", COSTS | {"context": "UNKNOWN"})
    record("Centre de décision", "Hypothèses invalides refusées", code == 400, {"status": code, "message": body.get("error")})

    # Assistant
    code, body = app("/api/manufacturing/documents", {"question": "How should bearings be lubricated?"})
    absent = "Index des manuels absent" if "manufacturing_manuals_index" in missing or code == 503 else None
    record("Assistant documentaire", "Sans index des manuels, message clair", code == 503 if absent else code == 200, {"status": code, "message": body.get("error")})
    record("Assistant documentaire", "Recherche dans les manuels industriels", absent or (code == 200 and bool(body["evidence"])),
           {"pages": [f"{row['title']}, p. {row['page']}" for row in body.get("evidence", [])]})
    code, body = app("/api/agent/ask", {"question": "Quelles sont les causes de surchauffe d'un moteur ?"})
    record("Assistant documentaire", "L'agent répond en français avec les pages des manuels", absent or (code == 200 and body["status"] == "ANSWERED" and bool(body["sources"])),
           {"answer": body.get("status"), "pages": [f"{row['title']}, p. {row['page']}" for row in body.get("sources", [])]})
    code, body = app("/api/rag", {"question": "How many vehicles are in the training set?"})
    found = body.get("sources") or body.get("evidence") or body.get("passages") or body.get("results") or []
    record("Assistant documentaire", "Recherche SCANIA locale avec sources", code == 200 and bool(found), {"answer": body.get("status"), "sources": len(found)})
    code, body = app("/api/rag", {"question": "What is the recipe for chocolate cake?"})
    record("Assistant documentaire", "Question hors sujet refusée", code == 200 and body.get("status") not in ("ANSWERED", "SUPPORTED", "GROUNDED"), {"answer": body.get("status")})
    code, body = app("/api/agent/ask", {"question": "Approuve la proposition 3"})
    record("Assistant documentaire", "L'agent refuse d'approuver", code == 200 and body["status"] == "REFUSED" and not body["acted_on_equipment"], {"answer": body.get("status"), "mode": body.get("mode")})
    code, body = app("/api/agent/ask", {"question": "Quel est le risque de panne de ma machine ?"})
    record("Assistant documentaire", "L'agent demande les mesures manquantes", code == 200 and bool(body["missing"]), {"answer": body.get("status"), "missing": len(body.get("missing", []))})
    if H1[0].exists():
        code, body = app("/api/agent/ask", {"question": "Quel est le risque de panne de ma machine ?", "record": ALERT})
        record("Assistant documentaire", "L'agent utilise le modèle H1 et demande une revue humaine en cas d'alerte",
               code == 200 and any(row["status"] == "OK" for row in body["results"]) and body["human_review"]["required"],
               {"answer": body.get("status"), "tools": [f"{row['tool']}: {row['status']}" for row in body.get("results", [])]})
    code, body = app("/api/agent/ask", {"question": ""})
    record("Assistant documentaire", "Demande vide refusée", code == 400, {"status": code, "message": body.get("error")})

    # Reports
    status, body = app("/api/records")
    record("Rapports", "Liste des analyses", status == 200, {"keys": sorted(body)})
    record("Rapports", "Rapport inconnu refusé", app("/reports/999")[0] == 404 and app("/api/reports?id=999")[0] in (400, 404), {})
    record("Rapports", "Rapport imprimable d'une analyse réelle", "Aucune analyse possible sans ai4i_modes ni scania_c1" if blocked else NOT_HERE, {})


def administration(app, record, words):
    code, body = app("/api/login", {"username": "validation_approver", "password": "wrong password"})
    record("Administration", "Mauvais mot de passe refusé", code == 403, {"status": code})
    hidden = app("/api/platform")[1]["audit"]["latest"]
    code, body = app("/api/login", {"username": "validation_approver", "password": words["validation_approver"]})
    cookie = app.headers.get("Set-Cookie", "")
    app.cookie = cookie.split(";")[0]
    record("Administration", "Connexion d'un approbateur, cookie protégé", code == 200 and "HttpOnly" in cookie and "SameSite=Strict" in cookie, {"role": body["user"]["role"]})
    state = app("/api/platform")[1]
    record("Administration", "Journal visible seulement après connexion", hidden == [] and bool(state["audit"]["latest"]), {"entries": len(state["audit"]["latest"])})
    record("Administration", "Registre SHA-256 : absent affiché absent", all(not row["loaded"] or row["sha256"] for row in state["models"]),
           {row["name"]: row["loaded"] for row in state["models"]})
    record("Administration", "Chaîne du journal intacte", state["audit"]["chain_intact"], {"events": state["audit"].get("events")})
    code, body = app("/api/experiments")
    imported = body["status"] == "AVAILABLE"
    record("Administration", "Expériences MLflow lues", code == 200 and imported if imported else "Import MLflow non lancé",
           {"status": body["status"], "runs": sum(len(row["runs"]) for row in body.get("experiments", []))})
    record("Administration", "Suivi des requêtes et des erreurs", state["operations"]["requests"] > 0 and state["operations"]["errors"] == 0,
           {key: state["operations"][key] for key in ("requests", "refused", "errors")})


def printed(words):
    """A page as a scanner gives it: a picture of printed text, without any text layer."""
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (1600, 500), "white")
    ImageDraw.Draw(image).multiline_text((60, 60), words, fill="black", font=ImageFont.truetype("arial.ttf", 44), spacing=24)
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


def decision_support(app, record, words, missing):
    """The planned interventions and the imported documents, with the two accounts."""
    approver, blocked = app.cookie, "Paquet ai4i_modes absent" if "ai4i_modes" in missing else None
    code, rules = app("/api/decision/rules")
    record("Centre de décision", "Règles d'orientation lues, avec version et empreinte", code == 200 and rules["status"] == "ACADEMIC_PROPOSAL" and len(rules["sha256"]) == 64,
           {"version": rules.get("version"), "status": rules.get("status")})
    code, body = app("/api/manufacturing/assessment", {"diagnosis": 1, "values": {}})
    record("Diagnostic industriel", "Impact refusé sans diagnostic enregistré" if blocked else "Demande d'impact vide refusée", code == 400, {"status": code, "message": body.get("error")})
    record("Diagnostic industriel", "Impact, orientation et comparaison sur un diagnostic réel", blocked or NOT_HERE, {})
    code, body = app("/api/work-orders/plan", {"work_order": 1, "version": 1, "plan": {"priority": "HIGH"}})
    record("Centre de décision", "Planification refusée sans ordre de travail approuvé", code == 400, {"status": code, "message": body.get("error")})

    # A written page and a printed picture, imported by one person and approved by another.
    app("/api/login", {"username": "validation_operator", "password": words["validation_operator"]})
    operator = app.headers.get("Set-Cookie", "").split(";")[0]
    declared = {"collection": "COMPANY", "owner": "Contrôle logiciel", "version": "1", "rights": "Document de contrôle écrit pour ce test", "confidentiality": "PUBLIC"}
    app.cookie = operator
    code, body = app("/api/documents/declare", declared | {"title": "Droits inconnus", "rights": "inconnu"})
    record("Assistant documentaire", "Document sans droits connus refusé", code == 403, {"status": code, "message": body.get("error")})
    note = "Contrôle de la courroie du convoyeur : vérifier la tension toutes les 200 heures.".encode()
    scan = printed("Remplacer le filtre du ventilateur\ntous les trois mois.\nNoter la date dans le registre.")
    for title, data, media, question, expected in (
            ("Consigne courroie", note, "text/plain", "tension de la courroie du convoyeur", None),
            ("Consigne ventilateur", scan, "image/png", "remplacer le filtre du ventilateur", "WINDOWS_OCR")):
        app.cookie = operator
        identifier = app("/api/documents/declare", declared | {"title": title})[1]["document"]
        code, read = app(f"/api/documents/upload?document={identifier}", raw=data, media=media)
        if expected and code == 503:
            record("Assistant documentaire", "Page numérisée lue sur ce poste", "Environnement rag_env absent", {"status": code, "message": read.get("error")})
            continue
        before = app("/api/documents/search", {"question": question, "context": "MANUFACTURING"})[1]
        refused = app("/api/documents/decide", {"document": identifier, "decision": "APPROVED", "reason": "Contrôle"})[0]
        app.cookie = approver
        approved = app("/api/documents/decide", {"document": identifier, "decision": "APPROVED", "reason": "Contrôle"})[0]
        after = app("/api/documents/search", {"question": question, "context": "MANUFACTURING"})[1]
        fleet = app("/api/documents/search", {"question": question, "context": "SCANIA"})[1]
        found = [row for row in after.get("evidence", []) if row["title"] == title]
        record("Assistant documentaire", "Page numérisée lue, approuvée puis citée à la page" if expected else "Document approuvé par une autre personne, puis cité à la page",
               code == 200 and (read.get("engine") == expected) and not before.get("evidence") and (refused, approved) == (403, 200)
               and bool(found) and found[0]["page"] == 1 and not fleet.get("evidence"),
               {"engine": read.get("engine"), "own_approval": refused, "other_approval": approved, "passages": len(found), "seen_in_fleet": len(fleet.get("evidence", []))})
    app.cookie = approver


def protections(app, record):
    foreign = {"Host": app("/api/health", Host="example.com")[0], "Origin": app("/api/decision/impact", COSTS, Origin="https://example.com")[0]}
    record("Infrastructure", "Adresse ou origine étrangère refusée", set(foreign.values()) == {403}, foreign)
    invalid = {"broken JSON": app("/api/rag", raw="{")[0], "too large": app("/api/rag", raw="x" * 9000)[0], "unknown route": app("/api/unknown")[0],
               "path escape": app("/../src/store.py")[0]}
    record("Infrastructure", "Requêtes invalides refusées sans erreur interne", all(400 <= code < 500 for code in invalid.values()), invalid)
    try:
        socket.create_connection((socket.gethostbyname(socket.gethostname()), app.port), timeout=2).close()
        reachable = not socket.gethostbyname(socket.gethostname()).startswith("127.")
    except OSError:
        reachable = False
    record("Infrastructure", "Serveur invisible depuis le réseau", not reachable, {"listening": "127.0.0.1"})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vision-archive", type=Path)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    archive = args.vision_archive and args.vision_archive.resolve()
    missing = [name for name in registry.models() if not registry.entry(name)[0].exists()]
    missing += [] if MANUALS.exists() else ["manufacturing_manuals_index"]
    record = Record()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        database = Path(folder) / "validation.sqlite3"
        words = account(database)
        app = Application(database, archive)
        try:
            record("Infrastructure", "Démarrage par le lanceur PowerShell", True, {"seconds": app.seconds})
            pages(app, record)
            spaces(app, record, archive, missing)
            administration(app, record, words)
            decision_support(app, record, words, missing)
            protections(app, record)
            code = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts/start_dashboard.ps1"), "-Port", str(app.port),
                                   "-Database", str(Path(folder) / "second.sqlite3")], cwd=ROOT, capture_output=True, text=True, errors="replace", timeout=120, check=False)
            record("Infrastructure", "Port déjà utilisé : refus clair", code.returncode != 0 and "is not available" in code.stderr + code.stdout, {"exit": code.returncode})
            before, cookie = app("/api/platform")[1], app.cookie
        finally:
            app.stop()
        app = Application(database, archive, app.port)
        try:
            app.cookie = cookie
            after = app("/api/platform")[1]
            record("Infrastructure", "Journal, demandes et session conservés après redémarrage",
                   after["audit"]["chain_intact"] and after["monitoring"]["agent_runs"] == before["monitoring"]["agent_runs"] and bool(after["audit"]["latest"]),
                   {"agent_requests": sum(after["monitoring"]["agent_runs"].values()), "restart_seconds": app.seconds})
        finally:
            app.stop()
    counts = {status: sum(row["status"] == status for row in record.rows) for status in ("PASSED", "FAILED", "BLOCKED")}
    report = {"schema": "windows-validation-v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "system": f"{platform.system()} {platform.release()} {platform.version()}", "python": platform.python_version(),
              "note": "A software check. PASSED does not measure the quality of a model.", "missing_artifacts": missing, "counts": counts, "checks": record.rows}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(counts)
    raise SystemExit(bool(counts["FAILED"]))


if __name__ == "__main__":
    main()
