r"""Start the installed application, its agent and MLflow with one command. Nothing is installed or trained.

    .\agent_env\.venv\Scripts\python.exe -m scripts.start_platform

--check starts the services, verifies their health, then stops its own processes.
Logs and the readiness record stay in the Git-ignored runtime directory. Without an imported MLflow history the
application starts alone and says so.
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

from src import groq_settings

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "data/raw/industrial_fault_images.zip"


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


def interpreter(folder):
    path = ROOT / folder / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return path if path.is_file() else None


def application(args):
    python = interpreter("agent_env")
    if python is None:
        raise ValueError("Environnement installé manquant : agent_env. Lancez une fois scripts/start_dashboard.ps1 -Agent.")
    if (args.ai4i_package is None) != (args.ai4i_integrity_sha256 is None) or (args.ai4i_explain and not args.ai4i_package):
        raise ValueError("Pour charger le modèle H1, donnez son dossier et son empreinte SHA-256.")
    archive = args.vision_archive or (ARCHIVE if ARCHIVE.is_file() else None)
    for path in filter(None, (archive, args.scania_train_dir, args.ai4i_package)):
        if not path.exists():
            raise ValueError(f"Fichier ou dossier introuvable : {path}")
    command = [str(python), "-m", "dashboard.server", "--port", str(args.port), "--database", str(args.database.resolve())]
    for option, value in (("--vision-archive", archive), ("--scania-train-dir", args.scania_train_dir), ("--ai4i-package", args.ai4i_package)):
        command += [option, str(value.resolve())] if value else []
    if args.ai4i_package:
        command += ["--ai4i-integrity-sha256", args.ai4i_integrity_sha256] + (["--ai4i-explain"] if args.ai4i_explain else [])
    return command


def tracking(port):
    """The MLflow command, or None with the reason. The application does not need MLflow to work."""
    store, python = ROOT / "data/processed/mlflow", interpreter("mlops_env")
    if python is None:
        return None, "environnement mlops_env absent"
    if not (store / "mlflow.db").is_file():
        return None, "historique non importé, exécutez scripts/start_mlflow.ps1 -ImportOnly"
    return [str(python), "-m", "mlflow", "server", "--host", "127.0.0.1", "--port", str(port), "--workers", "1",
            "--backend-store-uri", "sqlite:///" + (store / "mlflow.db").as_posix(),
            "--default-artifact-root", (store / "artifacts").as_uri()], None


def groq_environment(wanted):
    """The variables for the application only, and one sentence about them. The key itself is never shown."""
    if not wanted:
        return {}, "désactivé pour ce lancement"
    own = {key: value for key, value in os.environ.items() if key.startswith("GROQ_")}
    if own.get("GROQ_API_KEY"):
        return own, "clé fournie par cette fenêtre"
    try:
        saved = groq_settings.environment()
    except (ValueError, OSError) as exc:
        return {}, str(exc)
    return saved, "clé enregistrée chargée" if saved else "non configuré. Les règles et la recherche locales suffisent. Pour l'activer : python -m scripts.configure_groq"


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


def log_folder(root, moment):
    """A new folder for the logs of this start. Two starts at the same instant each keep their own."""
    name = moment.strftime("%Y%m%dT%H%M%S%fZ")
    for attempt in range(1, 100):
        folder = root / (name if attempt == 1 else f"{name}-{attempt}")
        try:
            folder.mkdir(parents=True)  # The system refuses an existing folder: no other start can take it in between.
            return folder
        except FileExistsError:
            continue
    raise RuntimeError("Impossible de créer le dossier des journaux de ce lancement.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--mlflow-port", type=int, default=5000)
    parser.add_argument("--no-mlflow", action="store_true", help="start the application only")
    parser.add_argument("--no-groq", action="store_true", help="ignore the saved Groq key, so that nothing can leave this computer")
    parser.add_argument("--vision-archive", type=Path, help="owner-local pinned Kaggle ZIP, default data/raw/industrial_fault_images.zip if present")
    parser.add_argument("--scania-train-dir", type=Path)
    parser.add_argument("--ai4i-package", type=Path)
    parser.add_argument("--ai4i-integrity-sha256")
    parser.add_argument("--ai4i-explain", action="store_true")
    parser.add_argument("--database", type=Path, default=ROOT / "data/processed/app/maintenance.sqlite3")
    parser.add_argument("--check", action="store_true", help="verify the health of the services, then stop them")
    args = parser.parse_args(argv)
    mlflow, absent = (None, "désactivé pour ce lancement") if args.no_mlflow else tracking(args.mlflow_port)
    available_ports([args.port, *([args.mlflow_port] if mlflow else [])])
    services = [("application", application(args), f"http://127.0.0.1:{args.port}/api/health")]
    if mlflow:
        services.append(("mlflow", mlflow, f"http://127.0.0.1:{args.mlflow_port}/health"))
    folder = log_folder(ROOT / "data/processed/app/runtime", datetime.now(timezone.utc))
    groq, groq_note = groq_environment(not args.no_groq)
    clean = {key: value for key, value in os.environ.items() if not key.startswith("GROQ_")}  # MLflow never receives the key.
    env = {"OPENBLAS_NUM_THREADS": "2", "OMP_NUM_THREADS": "2"} | clean | {
        "MLFLOW_DISABLE_TELEMETRY": "true", "DO_NOT_TRACK": "true", "MLFLOW_DISABLE_AGENT_HINT": "1",
        "MAINTENANCE_LAB_MLFLOW_PORT": str(args.mlflow_port), "PYTHONUTF8": "1"}
    running, logs = [], []
    try:
        for name, command, _ in services:
            log = (folder / f"{name}.log").open("w", encoding="utf-8")
            logs.append(log)
            options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
            running.append(subprocess.Popen(command, cwd=ROOT, env=env | (groq if name == "application" else {}), stdout=log, stderr=log, **options))
        print("Démarrage, environ une minute…", flush=True)
        deadline = time.monotonic() + 120
        statuses = [wait_ready(process, url, deadline) for process, (_, _, url) in zip(running, services, strict=True)]
        record = {"observed_utc": datetime.now(timezone.utc).isoformat(), "health_urls": [url for _, _, url in services],
                  "http_status": statuses, "mlflow": "STARTED" if mlflow else absent,
                  "scope": "Service readiness only, not model or provider validation."}
        (folder / "readiness.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Maintenance Lab : http://127.0.0.1:{args.port}/", flush=True)
        print(f"MLflow : http://127.0.0.1:{args.mlflow_port}/" if mlflow else f"MLflow non démarré : {absent}.", flush=True)
        print(f"Groq : {groq_note}.", flush=True)
        print(f"Logs : {folder}", flush=True)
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
