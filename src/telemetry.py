"""Software monitoring of the local server: requests, errors and latency.

Only the route name, the status and the duration are kept, by day. No question, reading, vehicle or
picture is recorded here. These figures describe the software, not the quality of a model or a machine.
"""
from collections import defaultdict
from datetime import datetime, timezone
import logging
from pathlib import Path
from sqlite3 import OperationalError
from threading import Lock
from time import monotonic
from traceback import extract_tb

LIMITS = (50, 200, 1000, 5000)  # Milliseconds. The last bucket holds everything slower.
FLUSH_AFTER = 25


def place(exc):
    """Where an error happened. Its message is left out: it may hold what a person typed."""
    frame = extract_tb(exc.__traceback__)[-1]
    return f"{Path(frame.filename).name} line {frame.lineno}"


class Telemetry:
    def __init__(self, store):
        self.store, self._lock, self._pending, self._events = store, Lock(), defaultdict(self._empty), 0
        self._writer, self._retry_after = Lock(), 0.0

    @staticmethod
    def _empty():
        return {"count": 0, "total_ms": 0.0, "max_ms": 0.0, "buckets": [0] * (len(LIMITS) + 1)}

    def record(self, route, status, milliseconds):
        day = datetime.now(timezone.utc).date().isoformat()
        with self._lock:
            row = self._pending[day, route, int(status)]
            row["count"] += 1
            row["total_ms"] += milliseconds
            row["max_ms"] = max(row["max_ms"], milliseconds)
            row["buckets"][sum(milliseconds > limit for limit in LIMITS)] += 1
            self._events += 1
            ready = self._events >= FLUSH_AFTER and monotonic() >= self._retry_after
        if ready:
            self.flush()

    def flush(self):
        with self._writer:
            with self._lock:
                pending, self._pending, self._events = self._pending, defaultdict(self._empty), 0
            if pending:
                try:
                    self.store.add_requests(pending)
                except OperationalError:
                    with self._lock:
                        for key, failed in pending.items():
                            queued = self._pending[key]
                            queued["count"] += failed["count"]
                            queued["total_ms"] += failed["total_ms"]
                            queued["max_ms"] = max(queued["max_ms"], failed["max_ms"])
                            queued["buckets"] = [a + b for a, b in zip(queued["buckets"], failed["buckets"], strict=True)]
                            self._events += failed["count"]
                        self._retry_after = monotonic() + 1
                    logging.getLogger(__name__).warning("Écriture des compteurs indisponible, mesures conservées en mémoire.")

    def summary(self):
        self.flush()
        routes, days = {}, set()
        for row in self.store.requests():
            days.add(row["day"])
            item = routes.setdefault(row["route"], {"requests": 0, "refused": 0, "errors": 0, "total_ms": 0.0, "max_ms": 0.0,
                                                    "buckets": [0] * (len(LIMITS) + 1)})
            item["requests"] += row["count"]
            # 503 is an announced missing model. The other 5xx are failures.
            item["errors"] += row["count"] if row["status"] >= 500 and row["status"] != 503 else 0
            item["refused"] += row["count"] if 400 <= row["status"] < 500 or row["status"] == 503 else 0
            item["total_ms"] += row["total_ms"]
            item["max_ms"] = max(item["max_ms"], row["max_ms"])
            item["buckets"] = [a + b for a, b in zip(item["buckets"], row["buckets"], strict=True)]
        rows = [{"route": route, "requests": item["requests"], "refused": item["refused"], "errors": item["errors"],
                 "mean_ms": round(item["total_ms"] / item["requests"], 1), "max_ms": round(item["max_ms"], 1),
                 "buckets": item["buckets"]} for route, item in routes.items()]
        with self._lock:
            pending = self._events
        return {"since": min(days, default=None), "limits_ms": list(LIMITS), "requests": sum(row["requests"] for row in rows),
                "pending_requests": pending,
                "refused": sum(row["refused"] for row in rows), "errors": sum(row["errors"] for row in rows),
                "routes": sorted(rows, key=lambda row: -row["requests"])}


def abstention(outcomes):
    """Share of diagnoses without a firm answer, from the recorded outcomes."""
    total = sum(outcomes.values())
    silent = sum(outcomes.get(name, 0) for name in ("UNCERTAIN", "OUT_OF_DISTRIBUTION", "INSUFFICIENT_INFORMATION"))
    return {"diagnoses": total, "without_firm_answer": silent, "out_of_distribution": outcomes.get("OUT_OF_DISTRIBUTION", 0),
            "rate": round(silent / total, 4) if total else None}
