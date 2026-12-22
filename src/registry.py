"""Committed register of local model packages. A package loads only when its bytes match."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "configs/model_registry.json"


class Unavailable(Exception):
    """A local model or index is not installed."""


def checked_bytes(path, digest):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch: {Path(path).name}")
    return data


def models():
    return json.loads(REGISTRY.read_text(encoding="utf-8"))["models"]


def entry(name):
    row = models()[name]
    return ROOT / row["path"], row["sha256"]
