"""Degraded situations and response times of the real application, on throwaway databases.

    agent_env\\.venv\\Scripts\\python.exe -m scripts.check_robustness --output result.json

It starts the server several times on a free port, in a temporary folder. It never touches the project's database. The readings are the
application's own AI4I Validation example. PASSED describes the software, not a model. The times hold for this computer only.
"""
import argparse
import http.client
import json
import os
import platform
import socket
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from secrets import token_urlsafe
from statistics import median
from tempfile import TemporaryDirectory

from src.registry import ROOT
from src.store import Store


class Server:
    """One run of the application. `stop` ends it, `kill` cuts it like a power failure."""

    def __init__(self, database, log, groq=None):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.log = log.open("a", encoding="utf-8")
        environment = {key: value for key, value in os.environ.items() if not key.startswith("GROQ_")} | (groq or {})  # Without `groq`, nothing leaves this computer.
        started = time.perf_counter()
        self.process = subprocess.Popen([sys.executable, "-m", "dashboard.server", "--port", str(self.port), "--database", str(database)],
                                        cwd=ROOT, env=environment, stdout=self.log, stderr=self.log)
        while self.process.poll() is None and time.perf_counter() - started < 90:
            try:
                self.call("GET", "/api/health")
                break
            except OSError:
                time.sleep(.1)
        self.start_seconds = round(time.perf_counter() - started, 1)

    def call(self, method, path, body=None, cookie=None, kind="application/json", headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        data = body if isinstance(body, bytes) else json.dumps(body).encode() if method == "POST" else None
        try:
            connection.request(method, path, data, {"Content-Type": kind} | ({"Cookie": cookie} if cookie else {}) | (headers or {}))
            response = connection.getresponse()
            text = response.read()
        finally:
            connection.close()
        self.cookie = response.getheader("Set-Cookie", "").split(";")[0]
        return response.status, json.loads(text) if "json" in response.getheader("Content-Type", "") else {}

    def sign_in(self, password):
        self.call("POST", "/api/login", {"username": "controle", "password": password})
        return self.cookie

    def stop(self, kill=False):
        if self.process.poll() is None:
            self.process.kill() if kill else self.process.terminate()
        self.process.wait()
        self.log.close()


def backup(*arguments):
    return subprocess.run([sys.executable, "-m", "src.backup", *map(str, arguments)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def situations(folder, password):
    rows, database, log = [], folder / "main.sqlite3", folder / "server.log"

    def note(name, passed, seen):
        rows.append({"situation": name, "status": "PASSED" if passed else "FAILED", "observed": str(seen)[:200]})

    Store(database).add_user("controle", password, "operator")
    server = Server(database, log)
    try:
        cookie = server.sign_in(password)
        record = server.call("GET", "/api/manufacturing/examples")[1]["examples"][2]["record"]
        part = {"name": "Foret", "kind": "PART", "quantity": 1, "note": None, "version": 0}
        status, reply = server.call("POST", "/api/manufacturing/predict", {"record": record | {"air_temperature_K": 25.0}}, cookie)
        note("Température saisie en degrés Celsius", status == 400 and "kelvins" in reply["error"], reply)
        status, reply = server.call("POST", "/api/manufacturing/predict", {"record": record | {"torque_Nm": 500.0}}, cookie)
        found = reply["prediction"]
        note("Mesures hors du domaine : ni panne annoncée ni explication", found["status"] == "OUT_OF_DISTRIBUTION" and not found["detected"]
             and not any(mode.get("contributions") for mode in found["modes"]), found["reasons"])
        status, reply = server.call("POST", "/api/manufacturing/predict", {"record": record}, cookie)
        status, reply = server.call("POST", f"/api/manufacturing/image?diagnosis={reply['id']}&component=cutting_tool", b"not a picture", cookie, "image/png")
        note("Fichier qui n'est pas une image", status in (400, 415, 503), reply)
        status, reply = server.call("POST", "/api/manufacturing/documents", {"question": "Quelle est la recette du tajine ?"}, cookie)
        note("Question hors des documents", status == 200 and not reply["citations"], reply["status"])
        status, reply = server.call("POST", "/api/decisions/decide", {"proposal": 1, "version": 1, "decision": "APPROVED", "reason": "x"})
        note("Décision sans compte", status == 403, reply)
        status, reply = server.call("POST", "/api/resources/save", part)
        note("Stock modifié sans compte", status == 403, reply)
        server.call("POST", "/api/resources/save", part, cookie)
        status, reply = server.call("POST", "/api/agent/ask", {"question": "Diagnostic de cette machine", "record": record, "cloud_consent": True}, cookie)
        note("Groq absent : réponse locale", status == 200 and reply["mode"] == "DETERMINISTIC", reply.get("mode", reply))
        lock = sqlite3.connect(database)
        lock.execute("BEGIN EXCLUSIVE")
        status, reply = server.call("POST", "/api/manufacturing/predict", {"record": record}, cookie)
        lock.rollback()
        lock.close()
        note("Base occupée par un autre programme", status == 503 and "occupée" in reply["error"], reply)
        note("Reprise ensuite", server.call("POST", "/api/manufacturing/predict", {"record": record}, cookie)[0] == 200, "200")
        total = server.call("GET", "/api/records", cookie=cookie)[1]["total"]
        made = backup("create", "--database", database, "--folder", folder / "saved")
        note("Sauvegarde pendant l'utilisation", made.returncode == 0, "copie relue et vérifiée" if made.returncode == 0 else made.stderr)
        saved = next((folder / "saved").glob("*.zip"))
        server.stop(kill=True)
        server = Server(database, log)
        note("Arrêt brutal puis redémarrage", server.call("GET", "/api/records", cookie=cookie)[1]["total"] == total, f"{total} enregistrements relus")
        server.stop()
        backup("restore", saved, folder / "restored")
        server = Server(folder / "restored/maintenance.sqlite3", log)
        cookie = server.sign_in(password)
        note("Restauration dans un nouveau dossier", server.call("GET", "/api/records", cookie=cookie)[1]["total"] == total
             and server.call("GET", "/api/resources", cookie=cookie)[1]["resources"][0]["name"] == "Foret", f"{total} enregistrements et le stock relus")
        server.stop()
        damaged = bytearray(saved.read_bytes())
        damaged[len(damaged) // 2] ^= 0xff
        (folder / "damaged.zip").write_bytes(damaged)
        refused = backup("restore", folder / "damaged.zip", folder / "refused")
        note("Sauvegarde abîmée", refused.returncode == 1 and "Traceback" not in refused.stderr, refused.stderr.strip())
        unreadable = folder / "unreadable.sqlite3"
        unreadable.write_bytes(b"not a database" * 300)
        server = Server(unreadable, log)
        note("Base illisible au démarrage", server.process.poll() == 1 and unreadable.read_bytes() == b"not a database" * 300, "arrêt annoncé, fichier intact")
    finally:
        server.stop()
    return rows


def memory(pid):
    """Working set in MB of the server and of the process that the virtual environment starts. Windows only."""
    if platform.system() != "Windows":
        return None
    script = (f"$p=@({pid})+@((Get-CimInstance Win32_Process -Filter 'ParentProcessId={pid}').ProcessId);"
              "[math]::Round((Get-Process -Id $p | Measure-Object WorkingSet64 -Sum).Sum/1MB)")
    found = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True)
    return int(found.stdout) if found.stdout.strip().isdecimal() else None


def timings(folder, password):
    database = folder / "times.sqlite3"
    Store(database).add_user("controle", password, "operator")
    server = Server(database, folder / "server.log")
    try:
        cookie = server.sign_in(password)
        record = server.call("GET", "/api/manufacturing/examples")[1]["examples"][2]["record"]
        diagnosis = server.call("POST", "/api/manufacturing/predict", {"record": record}, cookie)[1]["id"]
        routes = [("Page d'accueil", "GET", "/", None), ("Diagnostic complet", "POST", "/api/manufacturing/predict", {"record": record}),
                  ("Simulation avec courbe", "POST", "/api/manufacturing/simulate", {"before": record, "after": record | {"torque_Nm": 30.0}, "vary": "torque_Nm"}),
                  ("Recherche dans les manuels", "POST", "/api/manufacturing/documents", {"question": "bearing lubrication interval"}),
                  ("Question à l'agent sur un diagnostic", "POST", "/api/agent/ask", {"question": "Quelle est la probabilité de panne ?", "diagnosis": diagnosis})]
        status, fleet = server.call("GET", "/api/fleet/vehicles?sort=risk")
        if status == 200:
            vehicle = fleet["vehicles"][0]
            routes += [("Liste de la flotte", "GET", "/api/fleet/vehicles?sort=risk", None),
                       ("Analyse d'un véhicule", "POST", "/api/fleet/evaluate", {"vehicle": vehicle["vehicle"], "step": vehicle["last_step"]})]
        rows = []
        for name, method, path, body in routes:
            times, codes = [], set()
            for _ in range(15):
                started = time.perf_counter()
                codes.add(server.call(method, path, body, cookie)[0])
                times.append((time.perf_counter() - started) * 1000)
            rows.append({"operation": name, "requests": len(times), "statuses": sorted(codes), "median_ms": round(median(times)), "max_ms": round(max(times))})
        started = time.perf_counter()
        with ThreadPoolExecutor(8) as pool:
            codes = set(pool.map(lambda _: server.call("POST", "/api/manufacturing/predict", {"record": record}, cookie)[0], range(24)))
        together = {"clients": 8, "diagnoses": 24, "statuses": sorted(codes), "per_second": round(24 / (time.perf_counter() - started), 1)}
        return {"start_seconds": server.start_seconds, "memory_MB": memory(server.process.pid), "operations": rows, "simultaneous": together}
    finally:
        server.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    password = token_urlsafe(16)
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        times = timings(Path(folder), password)
        rows = situations(Path(folder), password)
    counts = {status: sum(row["status"] == status for row in rows) for status in ("PASSED", "FAILED")}
    report = {"schema": "robustness-v1", "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "counts": counts, "situations": rows, "times": times,
              "computer": {"system": platform.platform(), "python": platform.python_version(), "logical_processors": os.cpu_count()},
              "limits": "One computer, local connections, throwaway databases. The times are not a load test."}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(counts | {"times": times}, ensure_ascii=False, indent=1))
    return 1 if counts["FAILED"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
