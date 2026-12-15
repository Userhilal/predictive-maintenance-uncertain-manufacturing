"""H1 offline comparison with pinned Validation archives, no model selection."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from io import BytesIO

import numpy as np
import pandas as pd

from . import academic_freeze as f, evaluate_frozen_model as g, inference as h

# Runs in an isolated interpreter with the extracted package and physical inputs only.
WORKER = """
import json, sys, os
from pathlib import Path
from time import perf_counter
from statistics import median

def guard(event, args):
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path = Path(os.fsdecode(args[0]))
        if path.suffix.lower() == ".csv" or "processed" in path.parts or "reports" in path.parts:
            raise PermissionError("No dataset or experiment I/O")

sys.addaudithook(guard)
sys.path.insert(0, str(Path.cwd()))
from ai4i_inference import Predictor
records = json.load(sys.stdin)
t = perf_counter()
model = Predictor(Path.cwd(), sys.argv[1])
times = dict(load_ms=(perf_counter()-t)*1000)

def measure(key, n, fn):
    values = []
    for _ in range(n):
        start = perf_counter()
        result = fn()
        values.append((perf_counter()-start)*1000)
    times[key] = median(values)
    return result

model.predict(records[0])
measure("single_ms", 20, lambda: model.predict(records[0]))
plain = measure("batch_ms", 5, lambda: model.predict_batch(records))
if "shap" in sys.modules:
    raise RuntimeError("Eager SHAP import")
measure("first_explain_ms", 1, lambda: model.predict(records[0], explain=True))
measure("single_explain_ms", 20, lambda: model.predict(records[0], explain=True))
results = measure("batch_explain_ms", 3, lambda: model.predict_batch(records, explain=True))
for i, row in enumerate(records):
    if plain[i] != {k:v for k,v in results[i].items() if k != "explanation"}:
        raise RuntimeError("Explanation changed prediction")
    if model.predict(row, explain=True) != results[i]:
        raise RuntimeError("Individual/batch difference at position "+str(i))
print(json.dumps([times, results], allow_nan=False))
"""


def verify(archive, trusted):
    info = g.preflight()
    content = h.checked(archive, trusted)
    x = f.x
    meta = pd.read_csv(x.META, index_col="UDI")
    scores = pd.read_csv(x.B/"validation_uncertainty_scores.csv", index_col="source_udi",
                         converters={k: float for k in ("raw", "sigmoid", "entropy", "dispersion", "distance")})
    old = pd.read_csv(f.r.CD/"validation.csv", index_col="source_udi",
                      converters={"phi_"+k: float for k in x.NAMES})
    f.require(len(meta) == 1497 and meta.index.is_unique and
              meta.original_stage5_split.eq("validation").all(), "Validation population")
    for df in (scores, old):
        f.require(df.index.is_unique and set(df.index) == set(meta.index) and
                  np.array_equal(df.loc[meta.index].actual_failure, meta["Machine failure"]), "Alignment")
    scores, old = scores.loc[meta.index], old.loc[meta.index]
    frame = meta[["Type", *x.PHYSICAL]].copy()
    frame.columns = ["product_type", *h.FIELDS]
    records = frame.to_dict("records")
    with TemporaryDirectory() as tmp:
        with ZipFile(BytesIO(content)) as z:
            z.extractall(tmp)
        pin = f.sha256_file(Path(tmp)/"integrity.json")
        cmd = [sys.executable, "-B", "-I", "-c", WORKER, pin]
        proc = subprocess.run(cmd, input=json.dumps(records, allow_nan=False), cwd=tmp,
                              text=True, stdout=subprocess.PIPE, check=True)
        times, answers = json.loads(proc.stdout)
        demo = subprocess.check_output([sys.executable, "-B", "-m", "ai4i_inference", "--sha256",
                                        pin, "L", "300", "310", "1540", "40", "108"], cwd=tmp)
    result = pd.DataFrame(answers, index=meta.index)
    fields = dict(raw="raw_rf_score", sigmoid="calibrated_failure_probability",
                  entropy="normalized_entropy", dispersion="tree_dispersion", distance="distance_to_threshold")
    errors = {}
    for key, field in fields.items():
        errors[key] = x.cm.compare(result[field], scores[key])
    binary = scores.cell.isin(["tp", "fp"])
    decisions = np.where(old.pending_10, "REVIEW", np.where(binary, "ALERT", "NORMAL"))
    f.require(np.array_equal(binary, result.binary_prediction) and
              np.array_equal(decisions, result.selective_decision), "Frozen decisions")
    phi = np.array([[e["contributions"][k] for k in x.FEATURE_COLUMNS] for e in result.explanation])
    errors["phi"] = float(np.abs(phi-old[["phi_"+k for k in x.NAMES]].to_numpy()).max())
    errors["reference"] = max(abs(e["reference"]-f.REFERENCE) for e in result.explanation)
    errors["additivity"] = max(e["additivity_error"] for e in result.explanation)
    f.require(max(errors.values()) <= x.TOL, "SHAP parity")
    report = dict(scope="H1_VALIDATION_PARITY_ONLY", candidate=h.VERSION, status=h.STATUS,
                  archive=trusted, integrity=pin, utc=info["utc"], rows=len(result),
                  binary_matches=len(result), selective_matches=len(result), individual_matches=len(result),
                  max_errors=errors, milliseconds=times, demonstration=json.loads(demo),
                  validation_example=answers[0], environment=info["versions"], verifier=f.sha256_file(Path(__file__)),
                  sources={path.name:f.sha256_file(path) for path in [x.B/"validation_uncertainty_scores.csv",
                           f.r.CD/"validation.csv"]}, physical_sha256=x.META_HASH,
                  support_warning_rows=int(result.support_warnings.map(bool).sum()))
    dest = archive.parent/("parity_"+info["utc"]+".json")
    with dest.open("xb") as stream:
        stream.write(f.encoded(report))
    print(dest.name, f.sha256_file(dest), errors, times, report["support_warning_rows"])
    print(report["demonstration"], answers[0])


if __name__ == "__main__":
    sys.addaudithook(g.protect_files)
    parser = argparse.ArgumentParser()
    parser.add_argument("sha256")
    parser.add_argument("build", choices=[p.name for p in g.ROOT.glob("h1_*") if p.is_dir()])
    args = parser.parse_args()
    verify(g.ROOT/args.build/(h.VERSION+"-h1.zip"), args.sha256)
