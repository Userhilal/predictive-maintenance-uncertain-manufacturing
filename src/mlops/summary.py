"""What the application shows about MLflow. It reads one exported file and needs no MLflow package."""
import json
import socket

from src.registry import ROOT

HOST, PORT = "127.0.0.1", 5000
STORAGE = ROOT / "data/processed/mlflow"
SUMMARY = STORAGE / "summary.json"


def running(timeout=.3):
    try:
        with socket.create_connection((HOST, PORT), timeout):
            return True
    except OSError:
        return False


def read(path=SUMMARY):
    if not path.exists():
        return {"status": "NOT_IMPORTED", "server_running": running(), "address": f"http://{HOST}:{PORT}", "experiments": [], "models": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {"status": "AVAILABLE", "server_running": running(), "address": f"http://{HOST}:{PORT}", **data}
