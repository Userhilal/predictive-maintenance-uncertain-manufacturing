"""One complete internal S4 fit. Run from the repository root with python -m."""
import os

for key, n in {"OMP_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "1",
               "MKL_NUM_THREADS": "1", "BLIS_NUM_THREADS": "1"}.items():
    os.environ[key] = n

import csv
import ctypes
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

import joblib
import numpy as np
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_info

from . import loader as L
from .metrics import metrics

PROTOCOL = L.ROOT / "docs/modeling/scania_s4_protocol.md"
SAVE = L.s3.save
HASH = L.s3.index.sha256_file


def models():
    return dict(Dummy=DummyClassifier(strategy="prior", random_state=42),
                HGB=HistGradientBoostingClassifier(
                    loss="log_loss", learning_rate=0.1, max_iter=100,
                    max_leaf_nodes=31, min_samples_leaf=20, l2_regularization=0.0,
                    max_bins=255, early_stopping=False, class_weight=None, random_state=42))


def resources():
    info = dict(logical=os.cpu_count(), disk_free=shutil.disk_usage(L.ROOT).free)
    if sys.platform == "win32":
        mem = (ctypes.c_uint64 * 8)()
        mem[0] = ctypes.sizeof(mem)
        kernel = ctypes.windll.kernel32
        if not kernel.GlobalMemoryStatusEx(ctypes.byref(mem)):
            raise OSError("Memory status unavailable")
        info.update(total_RAM=mem[1], available_RAM=mem[2])
        counters = (ctypes.c_uint64 * 10)()
        counters[0] = ctypes.sizeof(counters)
        if ctypes.windll.psapi.GetProcessMemoryInfo(
                ctypes.c_void_p(-1), ctypes.byref(counters), ctypes.sizeof(counters)):
            info["peak_working_set"] = counters[1]
    return info


def experiment():
    if len(sys.argv) != 1:
        raise SystemExit("No inputs accepted")
    start = time.perf_counter()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = L.DATA / "processed/scania_s4_v1" / stamp
    L.s3.regular(out)
    subprocess.run(["git", "check-ignore", "-q", "--", out.relative_to(L.ROOT).as_posix()],
                   cwd=L.ROOT, check=True)
    sys.addaudithook(L.guard(out))
    L.require(sklearn.__version__ == "1.9.1", "Unexpected sklearn")
    candidates = models()
    for model in candidates.values():
        model._validate_params()
    before = resources()
    L.require(before["disk_free"] > 500_000_000 and
              before.get("available_RAM", 10**10) >= 4 * 2**30, "Insufficient resources")
    out.mkdir(parents=True, exist_ok=False)
    print(out, before, flush=True)
    with (out / "protocol.md").open("xb") as f:
        f.write(PROTOCOL.read_bytes())
    modules = [Path(__file__), Path(L.__file__), Path(__file__).with_name("metrics.py"),
               L.ROOT / "uv.lock", L.ROOT / "pyproject.toml", PROTOCOL]
    code = {p.relative_to(L.ROOT).as_posix(): HASH(p) for p in modules}
    SAVE(out / "configuration.json", dict(
        status="DEVELOPMENT_CANDIDATES_NOT_FROZEN", base_s3=L.PIN, code=code,
        python=sys.version, platform=platform.platform(), before=before,
        versions={k: version(k) for k in ("numpy", "scikit-learn", "scipy", "joblib",
                                          "threadpoolctl", "matplotlib")},
        threads=[(v["internal_api"], v["num_threads"]) for v in threadpool_info()],
        parameters={n: m.get_params() for n, m in candidates.items()}))
    started = time.perf_counter()
    train, hold, summary, sources = L.load()
    seconds = time.perf_counter() - started
    SAVE(out / "loader.json", dict(cohorts=summary, loading_seconds=seconds, sources=sources))
    SAVE(out / "alignment.json", dict(
        rows=1122452, supervised=len(train.y) + len(hold.y), lost=0,
        duplicates=0, vehicle_overlap=0, order="strictly increasing per vehicle",
        matched=["vehicle_id", "time_step", "original_csv_row", "observation_index",
                 "historical partition", "authenticated S3 status and binary target"],
        official="BLOCKED_TASK_TARGET_MISMATCH", test="locked"))
    print("Loaded", seconds, summary, resources(), flush=True)
    scores = {}
    results = {}
    for name, model in candidates.items():
        print("Starting", name, flush=True)
        t = time.perf_counter()
        model.fit(train.X, train.y)
        fit = time.perf_counter() - t
        L.require(model.classes_.tolist() == [0, 1], "Class order")
        if name == "HGB":
            L.require(model.n_iter_ == 100 and not model.do_early_stopping_, "HGB drift")
        t = time.perf_counter()
        p = model.predict_proba(hold.X)[:, 1].copy()
        predict = time.perf_counter() - t
        if name == "Dummy":
            L.require(np.all(p == train.y.mean()), "Incorrect prior")
        scores[name] = p
        results[name] = dict(
            fit_seconds=fit, predict_seconds=predict, raw=metrics(hold.y, p),
            vehicle=metrics(hold.y, p, hold.w), mean=float(p.mean()),
            quantiles_0_25_50_75_95_99_100=np.percentile(p, [0,25,50,75,95,99,100]).tolist(),
            distinct=int(np.unique(p).size))
        with (out / (name + ".joblib")).open("xb") as f:
            joblib.dump(model, f)
        print(name, results[name], flush=True)
    SAVE(out / "metrics.json", results)
    with (out / "holdout.csv").open("x", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["vehicle_id", "time_step", "original_csv_row", "observation_index",
                         "y", "weight", *scores])
        for key, y, w, p, q in zip(hold.keys, hold.y, hold.w, *scores.values(), strict=True):
            writer.writerow([*key, y, w, p, q])
    L.require(all(HASH(L.ROOT / k) == h for k, h in code.items()), "Code changed")
    outputs = {p.name: HASH(p) for p in out.iterdir()}
    evidence = SAVE(out / "training_manifest.json", dict(
        utc=stamp, seconds=time.perf_counter()-start, resources=resources(), outputs=outputs))
    print("Training manifest", HASH(evidence), flush=True)


if __name__ == "__main__":
    experiment()
