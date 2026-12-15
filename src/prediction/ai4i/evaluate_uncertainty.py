"""Authorized AI4I Task B experiment. Local results only."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
import os

import joblib
import numpy as np
import pandas as pd

from .candidate_model import ATOL, OUTPUT_ROOT, reconstruct, sources
from .feature_contract import PROJECT_ROOT, SOURCE_CONTRACT_PATH, sha256_file
from .uncertainty import batch, diagnostics, CELLS, THRESHOLD


def write_json(path, value):
    with path.open("x", encoding="utf8") as f:
        json.dump(value, f, indent=2, allow_nan=False, ensure_ascii=False)


def summary(values):
    return dict(mean=float(values.mean()), **dict(zip(
        ("min", "q25", "median", "q75", "max"),
        np.quantile(values, [0, .25, .5, .75, 1]).tolist())))


def run(authorized=False, reuse=None):
    bundle, v, raw, p, trees, errors = reconstruct(authorized, reuse)
    ids, y = v.udi.to_numpy(), v.y.to_numpy()
    d = diagnostics(p, trees)
    cell, positions, rows = batch(ids, y, p, d)
    if [int((cell == c).sum()) for c in CELLS] != [1406, 41, 9, 41]:
        raise ValueError("Reference decisions changed")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = OUTPUT_ROOT / ("task_b_" + stamp)
    out.mkdir(exist_ok=False)
    if reuse is None:
        joblib.dump(bundle, out / "candidate.joblib", compress=3)
        model_dir = out
    else:
        model_dir = reuse[0]
    model_hash = sha256_file(model_dir / "candidate.joblib")
    print("Verified candidate", model_dir.name, model_hash, flush=True)
    scores = pd.DataFrame(dict(source_udi=ids, actual_failure=y, cell=cell, raw=raw,
                               sigmoid=p, **d, **{"rank_"+k: r for k, r in positions.items()}))
    scores.to_csv(out / "validation_uncertainty_scores.csv", index=False)
    scores[cell == "fn"].sort_values("sigmoid").to_csv(out / "missed.csv", index=False)
    pd.DataFrame(rows).to_csv(out / "selective_metrics.csv", index=False)
    groups = {"all": np.ones(len(y), bool), **{name: cell == name for name in CELLS}}
    report = dict(status=bundle["status"], test_loaded=False, test_release_authorized=False,
                  validation_rows=len(p), unique_udi=len(set(ids)), labels_verified=True,
                  threshold=THRESHOLD, atol=ATOL, rtol=0, max_absolute_error=errors,
                  trees=len(trees), decision_disagreements=0,
                  indicators={name: {k: summary(x[idx]) for k, x in d.items()}
                              for name, idx in groups.items()}, review=rows)
    write_json(out / "uncertainty_report.json", report)
    from .uncertainty_plots import figures
    figures(out, scores, pd.DataFrame(rows))
    if sources() != bundle["sources"]:
        raise ValueError("Source changes during analysis")
    tracked = [*Path(__file__).parent.glob("*.py"), PROJECT_ROOT / "uv.lock",
               PROJECT_ROOT / "pyproject.toml",
               PROJECT_ROOT / "docs/modeling/ai4i_step513_task_b_protocol.md"]
    provenance = dict(
        utc=stamp, candidate_directory=model_dir.name, candidate_sha256=model_hash,
        fit_count=int(reuse is None), status=bundle["status"], sources=bundle["sources"],
        feature_columns=bundle["features"], contract=json.loads(SOURCE_CONTRACT_PATH.read_bytes()),
        versions={**bundle["versions"], "matplotlib": version("matplotlib")},
        rf_parameters=bundle["model"].get_params(), unchanged_inputs=True,
        git_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT,
                                         text=True).strip(),
        code_sha256={f.relative_to(PROJECT_ROOT).as_posix(): sha256_file(f) for f in tracked},
        output_sha256={f.relative_to(out).as_posix(): sha256_file(f)
                       for f in out.rglob("*") if f.is_file()})
    write_json(out / "provenance.json", provenance)
    print(out, errors, sha256_file(out / "provenance.json"))
    return out


def protect_files(event, args):
    """Additional process-local guard for the experiment CLI."""
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        name = Path(os.fsdecode(args[0])).name.lower()
        if name == "ai4i2020.csv" or name == "test.csv" or (
                name.endswith(".csv") and name.startswith(("ai4i_test_", "scania_"))):
            raise PermissionError("Protected data blocked")


if __name__ == "__main__":
    sys.addaudithook(protect_files)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorize-task-b", action="store_true", required=True)
    parser.add_argument("--reuse", nargs=2, metavar=("LOCAL_RUN", "TRUSTED_SHA256"))
    args = parser.parse_args()
    reuse = (OUTPUT_ROOT / args.reuse[0], args.reuse[1]) if args.reuse else None
    run(args.authorize_task_b, reuse)
