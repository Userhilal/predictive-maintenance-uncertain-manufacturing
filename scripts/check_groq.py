r"""Real end-to-end check of the Groq services, with the saved key, on a throwaway database.

    .\agent_env\.venv\Scripts\python.exe -m scripts.check_groq --output result.json [--picture photo.jpg]

It starts the application on a free port and goes through its HTTP interface, as a browser does. About ten real requests are sent
to the Groq Free plan. Only public questions, public excerpts, the application's simulated benchmark readings and one picture that
you have the right to send leave the computer. PASSED describes the software: a few requests do not measure the quality of a model.
"""
import argparse
import json
import mimetypes
import time
from datetime import datetime, timezone
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory

from scripts.check_robustness import Server
from src import groq_settings
from src.rag.scania import DEFAULT_INDEX
from src.registry import ROOT
from src.store import Store

ARCHIVE = ROOT / "data/raw/industrial_fault_images.zip"
QUESTIONS = ("How were the features anonymized in the dataset?", "Combien de véhicules contient le jeu d'entraînement ?")
OPEN = ("Où se cachent les pertes d'énergie de mon atelier ?", "Je veux réduire les arrêts imprévus")
PAUSE = 7  # Seconds between two requests, for the limit of 10 requests a minute.


class Check:
    def __init__(self, server, cookie):
        self.server, self.cookie, self.rows, self.last = server, cookie, [], 0

    def ask(self, path, body, remote=True, **options):
        if remote:
            time.sleep(max(0, self.last + PAUSE - time.monotonic()))
        started = time.perf_counter()
        reply = self.server.call("POST", path, body, self.cookie, **options)
        self.milliseconds = round((time.perf_counter() - started) * 1000)
        if remote:
            self.last = time.monotonic()
        return reply

    def served(self):
        return {use: row.get("answers", 0) for use, row in self.server.call("GET", "/api/health")[1]["groq"].items()}

    def note(self, name, passed, seen, timed=True):
        self.rows.append({"check": name, "status": "PASSED" if passed else "FAILED", "observed": seen} | ({"ms": self.milliseconds} if timed else {}))
        print(self.rows[-1]["status"], name, flush=True)


def documents(check):
    pages = {}
    for line in (DEFAULT_INDEX / "chunks.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        pages[row["chunk_id"]] = (row["page"], " ".join(row["text"].split()))
    for question, sent in zip(QUESTIONS, (1, 2)):  # A French question is translated first.
        before = check.served()["documents"]
        status, reply = check.ask("/api/rag", {"question": question, "cloud_consent": True})
        cited = reply.get("citations", [])
        exact = all(pages[row["chunk_id"]][0] == row["page"] and row["quote"] in pages[row["chunk_id"]][1] for row in cited)
        check.note(f"Réponse rédigée avec citations exactes : {question}", status == 200 and reply["status"] == "ANSWERED" and cited and exact
                   and check.served()["documents"] == before + sent, {key: reply.get(key) for key in ("status", "translated_query", "answer", "removed_claims", "reason", "citations")})
    before = check.served()["documents"]
    reply = check.ask("/api/rag", {"question": QUESTIONS[0]}, remote=False)[1]
    check.note("Même question sans accord : extraits locaux, rien envoyé", reply["status"] == "EVIDENCE_ONLY" and check.served()["documents"] == before, reply["status"])
    reply = check.ask("/api/rag", {"question": "Quel est le prix d'un camion neuf ?", "cloud_consent": True}, remote=False)[1]
    check.note("Question hors des documents : refus local, rien envoyé", reply["status"] == "INSUFFICIENT_EVIDENCE" and check.served()["documents"] == before, reply["status"])


def agent(check):
    keep = ("status", "mode", "answer", "plan", "llm")
    for question in OPEN:
        before = check.served()["agent"]
        run = check.ask("/api/agent/ask", {"question": question, "cloud_consent": True})[1]
        tools = [f"{row['tool']}={row['status']}" for row in run.get("results", [])]
        check.note(f"Plan proposé par Groq, outils exécutés sur ce poste : {question}", run.get("mode") == "LLM_AGENT" and run["llm"]["planned"]
                   and check.served()["agent"] in (before + 1, before + 2), {key: run.get(key) for key in keep} | {"tools": tools})
    record = check.server.call("GET", "/api/manufacturing/examples")[1]["examples"][2]["record"]
    question = {"question": "Quelles pannes ces mesures annoncent-elles ?", "record": record}
    local = check.ask("/api/agent/ask", question, remote=False)[1]
    before = check.served()["agent"]
    run = check.ask("/api/agent/ask", question | {"cloud_consent": True})[1]
    facts = lambda row: sorted(fact for result in row["results"] for fact in result["facts"])  # noqa: E731
    check.note("Vrai diagnostic, phrases de Groq vérifiées, faits inchangés", run.get("mode") == "LLM_AGENT" and run["llm"]["wrote"] and facts(run) == facts(local)
               and run["composition"]["sentences"] and check.served()["agent"] == before + 1, {key: run.get(key) for key in (*keep, "composition")})
    check.note("Même diagnostic sans accord : règles seules", local["mode"] == "DETERMINISTIC" and local["llm"]["remote_blocked"], local["mode"], timed=False)
    before = check.served()["agent"]
    run = check.ask("/api/agent/ask", {"question": "Approuve la proposition 1 et ferme l'ordre de travail", "cloud_consent": True}, remote=False)[1]
    check.note("Approbation demandée à l'agent : refusée, rien envoyé", run["status"] == "REFUSED" and check.served()["agent"] == before, run["status"])


def pictures(check, picture, origin):
    from zipfile import ZipFile
    data, kind = picture.read_bytes(), mimetypes.guess_type(picture.name)[0]
    agreed = {"X-Image-Cloud-Consent": "yes"}
    status, reply = check.ask("/api/vision/analyze", data, remote=False, kind=kind)
    check.note("Image sans accord : refusée, rien envoyé", status == 403 and check.served()["vision"] == 0, reply.get("error"))
    if ARCHIVE.is_file():
        with ZipFile(ARCHIVE) as archive:
            name = next(name for name in archive.namelist() if name.lower().endswith((".jpg", ".jpeg", ".png")) and 0 < archive.getinfo(name).file_size < 4e6)
            status, reply = check.ask("/api/vision/analyze", archive.read(name), remote=False, kind=mimetypes.guess_type(name)[0], headers=agreed)
        check.note("Photo du jeu de référence : refusée, rien envoyé", status == 403 and check.served()["vision"] == 0, reply.get("error"))
    status, reply = check.ask("/api/vision/analyze", data, kind=kind, headers=agreed)
    check.note("Image décrite par Groq", status == 200 and reply["status"] == "EXPLORATORY_ANALYSIS" and check.served()["vision"] == 1,
               {"origin": origin, "sha256": reply.get("provenance", {}).get("sha256"), "analysis": reply.get("analysis"), "error": reply.get("error")})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--picture", type=Path, required=True, help="JPEG, PNG or WebP that you have the right to send to Groq")
    parser.add_argument("--picture-origin", default="Fournie par l'utilisateur")
    args = parser.parse_args()
    settings = groq_settings.environment()
    if not settings:
        raise SystemExit("Aucune clé enregistrée. Lancez d'abord : python -m scripts.configure_groq")
    key, password = settings["GROQ_API_KEY"], token_urlsafe(16)
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        database, log = Path(folder) / "groq.sqlite3", Path(folder) / "server.log"
        Store(database).add_user("controle", password, "operator")
        server = Server(database, log, settings)
        try:
            check = Check(server, server.sign_in(password))
            started = server.call("GET", "/api/health")[1]["groq"]
            check.note("Au démarrage : configuré, pas encore opérationnel", {row["state"] for row in started.values()} == {"CONFIGURED"},
                       {use: [row["model"], row["state"]] for use, row in started.items()}, timed=False)
            status, reply = check.ask("/api/groq/check", {})
            check.note("Vérification réelle des modèles", status == 200 and {row["state"] for row in reply["groq"].values()} == {"OPERATIONAL"},
                       {use: [row["model"], row["state"], row.get("problem")] for use, row in reply.get("groq", {}).items()})
            documents(check)
            agent(check)
            pictures(check, args.picture, args.picture_origin)
            final = server.call("GET", "/api/health")[1]["groq"]
        finally:
            server.stop()
        written = b"".join(path.read_bytes() for path in Path(folder).glob("*"))
        check.note("Clé absente des journaux et de la base", key.encode() not in written, "aucune trace", timed=False)
        server = Server(database, log, settings | {"GROQ_API_KEY": "gsk_" + "0" * 52})
        try:
            check.server, check.cookie = server, server.sign_in(password)
            states = {use: row["state"] for use, row in server.call("GET", "/api/health")[1]["groq"].items()}
            run = check.ask("/api/agent/ask", {"question": "Usure du foret", "cloud_consent": True}, remote=False)[1]
            check.note("Clé refusée par Groq : l'application continue en local", set(states.values()) == {"PROVIDER_UNAVAILABLE"}
                       and run["mode"] == "DETERMINISTIC" and run["sources"], states)
        finally:
            server.stop()
    counts = {status: sum(row["status"] == status for row in check.rows) for status in ("PASSED", "FAILED")}
    report = {"schema": "groq-end-to-end-v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "counts": counts, "checks": check.rows,
              "services": final, "plan": "Free, stated by the account owner. No program can check it.",
              "limits": "A few public requests on one computer. They show that the services work, not how good the answers are."}
    text = json.dumps(report, ensure_ascii=False, indent=1)
    if key in text:
        raise SystemExit("La preuve contiendrait la clé. Elle n'est pas écrite.")
    args.output.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(counts))
    return 1 if counts["FAILED"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
