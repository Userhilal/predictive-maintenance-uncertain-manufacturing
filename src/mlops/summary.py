"""What the application shows about MLflow. It reads one exported file and needs no MLflow package."""
import json
import os
from http.client import HTTPConnection, HTTPException

from src.registry import ROOT

HOST, PORT = "127.0.0.1", 5000
STORAGE = ROOT / "data/processed/mlflow"
SUMMARY = STORAGE / "summary.json"


def port():
    configured = os.getenv("MAINTENANCE_LAB_MLFLOW_PORT", "")
    if configured.isascii() and configured.isdecimal() and len(configured) <= 5 and 1 <= int(configured) <= 65535:
        return int(configured)
    return PORT


def running(timeout=.3, *, server_port=None):
    connection = HTTPConnection(HOST, server_port or port(), timeout=timeout)
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        return response.status == 200 and response.read(16).strip() == b"OK"
    except (OSError, HTTPException):
        return False
    finally:
        connection.close()


def read(path=SUMMARY):
    server_port = port()
    server = {"server_running": running(server_port=server_port), "address": f"http://{HOST}:{server_port}"}
    if not path.exists():
        return {"status": "NOT_IMPORTED", **server, "experiments": [], "models": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {**data, "status": "AVAILABLE", **server}
