"""Send one valid and several invalid requests to every address of the application, on a throwaway database.

    agent_env\\.venv\\Scripts\\python.exe -m scripts.check_every_endpoint --output result.json --picture part.png

One complete case goes through its whole life: declaration, diagnosis, picture, impact, proposal, approval, plan, work, report. The list
of addresses is the server's own: an address without a valid and an invalid request is a failure of this check. Nothing leaves this computer.
"""
import argparse
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

from dashboard import server as application
from scripts.check_api_security import Campaign
from src.integration.evidence import PHOTO_INDEX

CARD = {"title": "Consigne d'essai", "collection": "COMPANY", "owner": "Essai", "version": "1.0", "rights": "Texte écrit pour cet essai", "confidentiality": "INTERNAL"}
TEXT = "Consigne de lubrification.\n\nLe graissage des paliers se fait toutes les deux cents heures. Essuyer le graisseur avant chaque apport.\n"


class Tour(Campaign):
    def __init__(self, folder):
        super().__init__(folder)
        self.seen = {}

    def try_(self, method, path, expected, body=None, who="operateur", kind="application/json", check=None):
        """One request. `expected` is the status, or the set of statuses that are right on a computer without an optional file."""
        status, reply = self.server.call(method, path, body, self.cookies.get(who), kind)
        address = path.partition("?")[0]
        right = status in (expected if isinstance(expected, set) else {expected}) and (check is None or bool(check(reply)))
        self.seen.setdefault(f"{method} {address if not address.startswith('/reports/') else '/reports/'}", []).append(
            {"request": path if method == "GET" else f"{len(body)} octets" if isinstance(body, bytes) else
             json.dumps({**body, "password": "masqué"} if isinstance(body, dict) and "password" in body else body, ensure_ascii=False)[:160], "as": who or "visiteur",
             "status": status, "error": reply.get("error") if isinstance(reply, dict) else None, "right": right, "valid_request": status < 400})
        if not right:
            print("FAILED", method, path, status, str(reply)[:200], flush=True)
        return reply

    def ok(self, method, path, body=None, **options):
        return self.try_(method, path, options.pop("expected", 200), body, **options)

    def bad(self, method, path, status, body=None, **options):
        return self.try_(method, path, status, body, **options)

    def run(self, picture):
        ok, bad, day = self.ok, self.bad, (datetime.now(timezone.utc) + timedelta(days=9)).strftime("%Y-%m-%dT08:00")
        # Reads without an argument
        for path in ("/api/health", "/api/status", "/api/overview", "/api/session", "/api/platform", "/api/records", "/api/monitoring", "/api/experiments",
                     "/api/evaluations", "/api/decisions", "/api/decision/rules", "/api/manufacturing/examples", "/api/agent/status", "/api/documents", "/api/readiness"):
            ok("GET", path, who=None, expected={200, 503} if path == "/api/readiness" else 200)
            bad("POST", path, 404, {})
        # Sign in
        bad("POST", "/api/login", 403, {"username": "operateur", "password": "faux"}, who=None)
        bad("POST", "/api/login", 400, {"username": "operateur"}, who=None)
        ok("POST", "/api/login", {"username": "operateur", "password": self.password}, who=None, check=lambda row: row["user"]["role"] == "operator")
        # Resources
        ok("POST", "/api/resources/save", {"name": "Foret", "kind": "PART", "quantity": 1, "note": None, "version": 0})
        bad("POST", "/api/resources/save", 400, {"name": "Foret", "kind": "PART", "quantity": -1, "note": None, "version": 1})
        bad("POST", "/api/resources/save", 409, {"name": "Foret", "kind": "PART", "quantity": 5, "note": None, "version": 9})
        bad("POST", "/api/resources/save", 403, {"name": "Clé", "kind": "TOOL", "quantity": 1, "note": None, "version": 0}, who=None)
        ok("GET", "/api/resources", check=lambda row: row["resources"][0]["name"] == "Foret")
        bad("GET", "/api/resources", 403, who=None)
        # Diagnosis
        record = self.get("/api/manufacturing/examples")[1]["examples"][2]["record"]
        case = ok("POST", "/api/manufacturing/predict", {"record": record}, check=lambda row: row["prediction"]["modes"])["id"]
        bad("POST", "/api/manufacturing/predict", 400, {"record": record | {"torque_Nm": -4}})
        ok("POST", "/api/manufacturing/predict", {"record": record | {"torque_Nm": None}},
           check=lambda row: row["prediction"]["status"] == "INSUFFICIENT_INFORMATION" and row["prediction"]["modes"] == [])  # Nothing is supposed.
        ok("POST", "/api/manufacturing/predict", {"record": record | {"torque_Nm": 500}}, check=lambda row: row["prediction"]["status"] == "OUT_OF_DISTRIBUTION")
        ok("POST", "/api/manufacturing/simulate", {"before": record, "after": record | {"torque_Nm": 20}, "vary": "torque_Nm"})
        bad("POST", "/api/manufacturing/simulate", 400, {"before": record, "after": record, "vary": "inconnu"})
        ok("GET", f"/api/manufacturing/diagnosis?id={case}", check=lambda row: row["record"] == record)
        bad("GET", "/api/manufacturing/diagnosis?id=99999", 400)
        bad("GET", "/api/manufacturing/diagnosis?id=abc", 400)
        ok("GET", f"/api/dossier?context=MANUFACTURING&id={case}", check=lambda row: len(row["steps"]) == 5)
        bad("GET", f"/api/dossier?context=AUTRE&id={case}", 400)
        # Picture
        address = f"/api/manufacturing/image?diagnosis={case}&component=unknown"
        ok("POST", address, picture, kind="image/png")
        bad("POST", address, {400, 415, 422}, b"not a picture", kind="image/png")
        bad("POST", address, {400, 415}, picture, kind="application/pdf")
        bad("POST", "/api/manufacturing/image?diagnosis=99999&component=unknown", 400, picture, kind="image/png")
        ok("POST", "/api/manufacturing/image/remove", {"diagnosis": case})
        bad("POST", "/api/manufacturing/image/remove", 400, {"diagnosis": 99999})
        with PHOTO_INDEX.open(encoding="utf-8-sig", newline="") as stream:  # The catalogue of names only: no picture is read.
            kept = next(row for row in csv.DictReader(stream) if row["review_disposition"] == "RETAIN_FOR_EXPLORATORY_REFERENCE")
        name, identifier = kept["canonical_original_reference"].rpartition("/")[2][:20], kept["image_id"]
        ok("GET", f"/api/vision/search?q={quote(name)}", check=lambda row: row["total"] >= 1)
        bad("GET", "/api/vision/search?q=", 400)
        ok("GET", f"/api/vision?image_id={identifier}")
        bad("GET", "/api/vision?image_id=absent", {400, 404})
        ok("GET", f"/api/vision/preview?image_id={identifier}", expected={200, 404})
        bad("GET", "/api/vision/preview?image_id=absent", 404)
        ok("POST", "/api/manufacturing/catalog-image", {"diagnosis": case, "image_id": identifier, "component": "unknown"}, expected={200, 400, 503})
        bad("POST", "/api/manufacturing/catalog-image", {400, 503}, {"diagnosis": case, "image_id": "absent", "component": "unknown"})
        ok("POST", "/api/vision/upload", picture, kind="image/png")
        bad("POST", "/api/vision/upload", {400, 415, 422}, b"not a picture", kind="image/png")
        bad("POST", "/api/vision/analyze", {400, 403, 415, 503}, picture, kind="image/png")
        # Documents
        ok("POST", "/api/manufacturing/documents", {"question": "How often should bearings be lubricated?"}, check=lambda row: row["evidence"])
        ok("POST", "/api/manufacturing/documents", {"question": "Quel est le meilleur restaurant de Rabat ?"}, check=lambda row: row["status"] == "INSUFFICIENT_EVIDENCE")
        bad("POST", "/api/manufacturing/documents", 400, {"question": ""})
        document = ok("POST", "/api/documents/declare", CARD)["document"]
        bad("POST", "/api/documents/declare", 403, CARD | {"rights": "inconnus"})
        bad("POST", "/api/documents/declare", 400, CARD | {"collection": "AUTRE"})
        bad("POST", "/api/documents/declare", 403, CARD, who=None)
        ok("POST", f"/api/documents/upload?document={document}", TEXT.encode(), kind="text/plain")
        bad("POST", f"/api/documents/upload?document={document}", 403, TEXT.encode(), kind="text/plain", who=None)
        bad("POST", "/api/documents/upload?document=999", {400, 409}, TEXT.encode(), kind="text/plain")
        bad("POST", "/api/documents/decide", 403, {"document": document, "decision": "APPROVED", "reason": "x"})
        ok("POST", "/api/documents/decide", {"document": document, "decision": "APPROVED", "reason": "Relu"}, who="approbateur")
        bad("POST", "/api/documents/decide", 409, {"document": document, "decision": "APPROVED", "reason": "Relu"}, who="approbateur")
        ok("POST", "/api/documents/search", {"question": "graissage des paliers", "context": "MANUFACTURING"})
        bad("POST", "/api/documents/search", 400, {"question": "graissage", "context": "AUTRE"})
        ok("GET", f"/api/documents/file?id={document}")
        bad("GET", f"/api/documents/file?id={document}", {403, 404}, who=None)
        ok("GET", f"/api/documents/page?id={document}&page=1")
        bad("GET", f"/api/documents/page?id={document}&page=99", {400, 404})
        # Decision
        ok("POST", "/api/manufacturing/assessment", {"diagnosis": case, "values": self.assessment_values()})
        bad("POST", "/api/manufacturing/assessment", 400, {"diagnosis": case, "values": self.assessment_values() | {"criticality": "ENORME"}})
        proposal = ok("POST", "/api/manufacturing/proposal", {"diagnosis": case, "action": "INSPECT", "reason": "Contrôle", "plan": self.plan()})["proposal_id"]
        bad("POST", "/api/manufacturing/proposal", 409, {"diagnosis": case, "action": "INSPECT", "reason": "Contrôle", "plan": self.plan()})
        bad("POST", "/api/manufacturing/proposal", 403, {"diagnosis": case, "action": "INSPECT", "reason": "Contrôle", "plan": self.plan()}, who=None)
        choice = {"proposal": proposal, "version": 1, "decision": "APPROVED", "reason": "Accord"}
        bad("POST", "/api/decisions/decide", 403, choice)
        bad("POST", "/api/decisions/decide", 409, choice | {"version": 7}, who="approbateur")
        order = ok("POST", "/api/decisions/decide", choice, who="approbateur")["work_order_id"]
        bad("POST", "/api/decisions/decide", 409, choice, who="approbateur")
        ok("POST", "/api/work-orders/plan", {"work_order": order, "version": 1, "plan": self.plan(day)})
        bad("POST", "/api/work-orders/plan", 409, {"work_order": order, "version": 1, "plan": self.plan(day)})
        bad("POST", "/api/work-orders/plan", 400, {"work_order": order, "version": 2, "plan": self.plan(day) | {"hours": -2}})
        bad("POST", "/api/work-orders/advance", 409, {"work_order": order, "status": "DONE", "note": "x"})
        for status, note in (("IN_PROGRESS", None), ("ON_HOLD", "Pièce attendue"), ("IN_PROGRESS", None), ("DONE", "Foret remplacé")):
            ok("POST", "/api/work-orders/advance", {"work_order": order, "status": status} | ({"note": note} if note else {}))
        bad("POST", "/api/work-orders/advance", 409, {"work_order": order, "status": "IN_PROGRESS"})
        ok("POST", "/api/decision/impact", {key: value for key, value in self.assessment_values().items()})
        bad("POST", "/api/decision/impact", 400, {"context_id": "x"})
        # Fleet
        vehicle = ok("GET", "/api/fleet/vehicles?sort=risk")["vehicles"][0]
        bad("GET", "/api/fleet/vehicles?offset=abc", 400)
        ok("GET", f"/api/fleet/vehicle?id={vehicle['vehicle']}")
        bad("GET", "/api/fleet/vehicle?id=999999999", 400)
        reading = ok("POST", "/api/fleet/evaluate", {"vehicle": vehicle["vehicle"], "step": vehicle["last_step"]})["id"]
        bad("POST", "/api/fleet/evaluate", 400, {"vehicle": vehicle["vehicle"], "step": -1})
        ok("GET", f"/api/fleet/evaluation?id={reading}")
        bad("GET", "/api/fleet/evaluation?id=99999", 400)
        bad("GET", f"/api/fleet/evaluation?id={case}", 400)  # A diagnosis of a machine is not an analysis of a vehicle.
        ok("POST", "/api/fleet/report", {"evaluation": reading})
        bad("POST", "/api/fleet/report", 400, {"evaluation": 99999})
        # Reports
        report = ok("POST", "/api/manufacturing/report", {"diagnosis": case})["report"]
        report = report["id"] if isinstance(report, dict) else report
        bad("POST", "/api/manufacturing/report", 400, {"diagnosis": 99999})
        ok("GET", f"/api/reports?id={report}")
        bad("GET", "/api/reports?id=99999", {400, 404})
        ok("GET", f"/reports/{report}")
        bad("GET", "/reports/99999", 404)
        # Agent
        run = ok("POST", "/api/agent/ask", {"question": "Où en est ce dossier ?", "diagnosis": case}, check=lambda row: row["mode"] == "DETERMINISTIC" and row["acted_on_equipment"] is False)["id"]
        bad("POST", "/api/agent/ask", 400, {"question": ""})
        ok("GET", f"/api/agent/run?id={run}")
        bad("GET", f"/api/agent/run?id={run}", {400, 403}, who="approbateur")
        ok("GET", "/api/agent/runs")
        bad("GET", "/api/agent/runs", 403, who=None)
        # Research and external services
        ok("POST", "/api/rag", {"question": "How were the features anonymized in the dataset?"}, check=lambda row: row["status"] in ("EVIDENCE_ONLY", "VERIFIED_REFERENCE_ANSWER"))
        bad("POST", "/api/rag", 400, {"question": ""})
        bad("POST", "/api/ai4i", {400, 503}, {"a": 1})
        ok("POST", "/api/ai4i", record, expected={200, 400, 503})
        bad("POST", "/api/scania/predict", {400, 503}, {"context_id": "absent"})
        bad("POST", "/api/groq/check", 403, {}, who=None)
        bad("POST", "/api/groq/check", 503, {})  # No key on this server: it says so and calls nobody.
        # Sign out ends the session on the server too.
        self.cookies["sortant"] = self.sign_in("operateur2")
        ok("POST", "/api/logout", {}, who="sortant")
        self.try_("GET", "/api/resources", 403, who="sortant")
        bad("GET", "/api/inconnue", 404)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--picture", type=Path, required=True, help="a PNG picture that may be used here")
    args = parser.parse_args()
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        tour = Tour(Path(folder))
        try:
            tour.run(args.picture.read_bytes())
            audit = tour.get("/api/platform")[1]["audit"]
        finally:
            tour.server.stop()
        errors = [line for line in (Path(folder) / "server.log").read_text(encoding="utf-8", errors="replace").splitlines() if "Traceback" in line]
    methods = {path: ("GET",) if path in application.platform_api.GET else ("POST",) for path in application.platform_api.GET | application.platform_api.POST}
    absent = sorted(path for path in application.ROUTES if not any(key.endswith(" " + path) for key in tour.seen))
    rows = [{"address": key, "right": all(row["right"] for row in rows), "requests": rows} for key, rows in sorted(tour.seen.items())]
    wrong = [row["address"] for row in rows if not row["right"]]
    result = {"schema": "every-endpoint-v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "addresses_of_the_server": len(application.ROUTES),
              "addresses_not_tried": absent, "requests": sum(len(row["requests"]) for row in rows), "wrong": wrong, "tracebacks": len(errors),
              "audit": {key: audit[key] for key in ("events", "valid") if key in audit}, "declared_by_the_platform": len(methods), "rows": rows}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print({key: result[key] for key in ("addresses_of_the_server", "addresses_not_tried", "requests", "wrong", "tracebacks", "audit")})
    raise SystemExit(bool(wrong or absent or errors))


if __name__ == "__main__":
    main()
