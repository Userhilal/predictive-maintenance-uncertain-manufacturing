r"""Start the installed Windows platform and MLflow without installing or training.

    .\agent_env\.venv\Scripts\python.exe -m scripts.start_platform

--check starts both services, verifies their health, then stops its own process trees.
Logs and the readiness record stay in the Git-ignored runtime directory.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def available_ports(ports):
    if len(set(ports)) != len(ports):
        raise ValueError("Choisissez deux ports différents.")
    for port in ports:
        if not 1 <= port <= 65535:
            raise ValueError("Les ports doivent être compris entre 1 et 65535.")
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                raise ValueError(f"Le port {port} est occupé. Aucun service existant ne sera arrêté.") from None


def commands(port, mlflow_port, archive, database):
    """Use only the installed locked environments and the existing tracking store."""
    def interpreter(folder):
        path = ROOT / folder / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not path.is_file():
            raise ValueError(f"Environnement installé manquant : {folder}. Voir dashboard/README.md.")
        return str(path)

    tracking = ROOT / "data/processed/mlflow"
    if not (tracking / "mlflow.db").is_file():
        raise ValueError("Historique MLflow absent. Exécutez scripts/start_mlflow.ps1 -ImportOnly.")
    if not archive.is_file():
        raise ValueError("Archive des photos absente. Indiquez --vision-archive avec le fichier authentique.")
    return [
        ("application", [interpreter("agent_env"), "-m", "dashboard.server", "--port", str(port),
                         "--vision-archive", str(archive), "--database", str(database)]),
        ("mlflow", [interpreter("mlops_env"), "-m", "mlflow", "server", "--host", "127.0.0.1",
                    "--port", str(mlflow_port), "--workers", "1", "--backend-store-uri",
                    "sqlite:///" + (tracking / "mlflow.db").as_posix(), "--default-artifact-root",
                    (tracking / "artifacts").as_uri()]),
    ]


def wait_ready(process, url, deadline):
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Un service s'est arrêté (code {process.returncode}). Consultez ses logs.")
        try:
            with urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return response.status
        except OSError:
            pass
        time.sleep(.25)
    raise RuntimeError(f"Le service ne répond pas dans le délai prévu : {url}")


def stop(process):
    if process.poll() is not None:
        return
    if os.name == "nt":
        # Only this launcher's child and its descendants; never a port-based kill.
        result = subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if result.returncode and process.poll() is None:
            raise RuntimeError(f"Arrêt refusé pour le processus de ce lancement : PID {process.pid}.")
    else:
        os.killpg(process.pid, signal.SIGTERM)
    process.wait(timeout=20)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--mlflow-port", type=int, default=5000)
    parser.add_argument("--vision-archive", type=Path, default=ROOT / "data/raw/industrial_fault_images.zip")
    parser.add_argument("--database", type=Path, default=ROOT / "data/processed/app/maintenance.sqlite3")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if os.getenv("AGENT_LLM_MODEL", "").strip():
        raise ValueError("Laissez AGENT_LLM_MODEL vide : cette reprise n'utilise aucun LLM génératif local.")
    available_ports([args.port, args.mlflow_port])
    services = commands(args.port, args.mlflow_port, args.vision_archive.resolve(), args.database.resolve())
    folder = ROOT / "data/processed/app/runtime" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True)
    env = dict(os.environ, MLFLOW_DISABLE_TELEMETRY="true", DO_NOT_TRACK="true", MLFLOW_DISABLE_AGENT_HINT="1")
    running, logs = [], []
    try:
        for name, command in services:
            log = (folder / f"{name}.log").open("w", encoding="utf-8")
            logs.append(log)
            options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
            running.append(subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=log, **options))
        urls = [f"http://127.0.0.1:{args.port}/api/health", f"http://127.0.0.1:{args.mlflow_port}/health"]
        deadline = time.monotonic() + 120
        statuses = [wait_ready(process, url, deadline) for process, url in zip(running, urls)]
        record = {"observed_utc": datetime.now(timezone.utc).isoformat(), "health_urls": urls,
                  "http_status": statuses, "scope": "Service readiness only, not model or provider validation."}
        (folder / "readiness.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        print(f"Maintenance Lab : http://127.0.0.1:{args.port}/\nMLflow : http://127.0.0.1:{args.mlflow_port}/\nLogs : {folder}", flush=True)
        if not args.check:
            print("Ctrl+C arrête uniquement les services de ce lancement.", flush=True)
            while all(process.poll() is None for process in running):
                time.sleep(.5)
            raise RuntimeError("Un service s'est arrêté. Consultez les logs du lancement.")
    except KeyboardInterrupt:
        pass
    finally:
        cleanup_errors = []
        for process in reversed(running):
            try:
                stop(process)
            except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
                cleanup_errors.append(str(exc))
        for log in logs:
            log.close()
        if cleanup_errors:
            raise RuntimeError(" ; ".join(cleanup_errors))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError, OSError) as exc:
        raise SystemExit(str(exc)) from None
