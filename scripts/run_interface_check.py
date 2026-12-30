"""Check the whole interface in a real browser, on a throwaway database, then again after a restart of the server.

    python -m scripts.run_interface_check --output outputs/interface [--vision-archive ARCHIVE.zip]

Needs Node.js 20 or later and Edge or Chrome. Values typed by this script are software test values, named as such. The picture
comes from the local archive and is deleted with the temporary folder. Screenshots are taken by the browser.
"""
import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from src.store import Store

ROOT = Path(__file__).resolve().parents[1]
PAPER = "Contrôler l'alignement de l'accouplement chaque mois avec un comparateur. Texte écrit pour vérifier le logiciel."


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def start(port, database, archive, log):
    command = [sys.executable, "-m", "dashboard.server", "--port", str(port), "--database", str(database)]
    process = subprocess.Popen(command + (["--vision-archive", str(archive)] if archive else []), cwd=ROOT, stdout=log, stderr=log)
    for _ in range(180):
        if process.poll() is not None:
            raise RuntimeError("The application stopped while starting. Read server.log.")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2):
                return process
        except OSError:
            time.sleep(.5)
    process.terminate()
    raise RuntimeError("The application did not answer in 90 s.")


def picture(archive, folder):
    with ZipFile(archive) as pictures:
        name = next(name for name in sorted(pictures.namelist()) if name.lower().endswith((".jpg", ".jpeg")) and "wear" in name.lower())
        path = folder / "picture.jpg"
        path.write_bytes(pictures.read(name))
    return path


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--vision-archive", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    started, rows = datetime.now(timezone.utc), []
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    changed = subprocess.run(["git", "status", "--porcelain", "--", "src", "dashboard"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder, open(args.output / "server.log", "w", encoding="utf-8") as log:
        folder = Path(folder)
        accounts = {role: {"username": f"{role}.test", "password": secrets.token_urlsafe(16)} for role in ("operator", "approver")}
        store = Store(folder / "check.sqlite3")
        for role, account in accounts.items():
            store.add_user(account["username"], account["password"], role)
        (folder / "consigne.txt").write_text(PAPER, encoding="utf-8")
        for phase in ("first", "restart"):
            port = free_port()
            server = start(port, store.path, args.vision_archive, log)
            try:
                options = folder / f"{phase}.json"
                options.write_text(json.dumps({"url": f"http://127.0.0.1:{port}", "phase": phase, "shots": str((args.output / "captures").resolve()), "accounts": accounts,
                                               "picture": str(picture(args.vision_archive, folder)) if args.vision_archive else None,
                                               "document": str(folder / "consigne.txt")}), encoding="utf-8")
                done = subprocess.run(["node", "--no-warnings", "--experimental-websocket", str(ROOT / "scripts/check_interface.mjs"), str(options)],
                                      cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=os.environ, timeout=900)
                # Keep startup failures as evidence as well: without stderr a failed
                # browser run only reported the phase and lost its useful diagnosis.
                (args.output / f"browser-{phase}.log").write_bytes(done.stderr)
                if done.returncode or not done.stdout.strip():
                    raise RuntimeError(f"The browser script stopped in phase {phase} (exit {done.returncode}). "
                                       f"Read browser-{phase}.log in the output folder.")
                rows += json.loads(done.stdout)
            finally:
                server.terminate()
                server.wait(20)
    counts = {status: sum(row["status"] == status for row in rows) for status in ("PASSED", "FAILED")}
    report = {"schema": "interface-check-v1", "commit": commit, "uncommitted_changes": bool(changed), "started": started.isoformat(timespec="seconds"),
              "duration_s": round((datetime.now(timezone.utc) - started).total_seconds()), "counts": counts, "steps": rows,
              "note": "Costs, equipment and reasons are software test values. Model scores come from the registered packages."}
    (args.output / "interface_check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(counts))
    return 1 if counts["FAILED"] else 0


if __name__ == "__main__":
    sys.exit(main())
