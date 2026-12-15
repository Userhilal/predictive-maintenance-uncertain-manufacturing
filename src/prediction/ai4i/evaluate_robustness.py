"""AI4I E. Explicit Validation-only measurement stress experiment."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
from PIL import Image

from . import robustness as r
from .evaluate_uncertainty import protect_files, write_json
from .feature_contract import PROJECT_ROOT, sha256_file
from .robustness import x

PROTOCOL = PROJECT_ROOT / "docs/modeling/ai4i_step513_task_e_protocol.md"


def validate(out):
    report = json.loads((out / "report.json").read_bytes())
    pred = pd.read_csv(out / "scenarios.csv")
    reviews = pd.read_csv(out / "reviews.csv")
    phi = pd.read_csv(out / "shap.csv")
    paired = pd.read_csv(out / "paired.csv")
    invalid = pd.read_csv(out / "exclusions.csv")
    if (len(pred) != 43 or len(reviews) != 86 or len(phi) != report["shap_rows"]
            or len(paired) != pred.n.sum() or len(paired)+len(invalid) != 1497*43
            or paired.duplicated(["scenario", "source_udi"]).any()
            or not (pred.tp+pred.fn == pred.failures).all()
            or not (pred.tn+pred.fp+pred.failures == pred.n).all()
            or not (pred.up+pred.down == pred.flips).all()
            or not (reviews.auto_tp+reviews.auto_fn+reviews.pending_failures
                    == reviews.scenario.map(pred.set_index("scenario").failures)).all()
            or not reviews.loc[reviews.policy.eq("batch"), "pending"].eq(149).all()
            or not np.allclose(phi.signed, phi.raw_delta, atol=x.TOL, rtol=0)
            or report["max_additivity_error"] > x.TOL):
        raise ValueError("Invalid paired results")
    images = list(out.glob("*.png"))
    if len(images) != 8:
        raise ValueError("Figure count")
    for file in images:
        with Image.open(file) as im:
            if min(im.size) < 1000:
                raise ValueError("Figure resolution")
            im.verify()


def run(authorized=False):
    if authorized is not True:
        raise PermissionError("--authorize-e required")
    from .robustness_plots import draw
    cd = r.verify_cd()
    bundle, X, c, old, selected, contract, errors = r.inputs()
    zero, support, invalid = r.transform(X, r.perturb(c, "Zero", 0, 0), contract)
    if len(invalid) or not np.allclose(zero, X, rtol=0, atol=1e-10):
        raise ValueError("Invalid original transformation")
    null = r.predict(bundle, zero)
    for name in null:
        errors["zero_"+name] = x.cm.compare(null[name], c[name])
    base = json.loads((r.CD / "report.json").read_bytes())["base"]
    full = set(c.index[c.pending_10])
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = x.cm.OUTPUT_ROOT / ("task_e_" + stamp)
    subprocess.run(["git", "check-ignore", "-q", str(out / "paired.csv")],
                   cwd=PROJECT_ROOT, check=True)
    out.mkdir(exist_ok=False)
    print(out, flush=True)
    results, reviews, exclusions, effects, pairs = [], [], [], [], []
    maxerr = 0.
    for family, level, sign in r.scenarios():
        ident = f"{family}_{level}_{sign:+d}"
        fields = dict(scenario=ident, family=family, level=level, sign=sign)
        values = r.perturb(c, family, level, sign)
        Z, flags, bad = r.transform(X, values, contract)
        if len(bad):
            exclusions.append(bad.to_frame().assign(scenario=ident))
        current = c.loc[Z.index]
        pred = r.predict(bundle, Z)
        metrics, policies = r.compare(current, pred, full)
        results.append(dict(**fields, **metrics, excluded=len(bad),
                            **{"outside_"+k: int(v) for k, v in flags.sum().items()},
                            **{"before_"+k: int(v) for k, v in support.loc[Z.index].sum().items()}))
        reviews.extend([{**fields, **item} for item in policies])
        pairs.append(pred.join(flags.add_prefix("outside_")).assign(
            scenario=ident, initial_fn=current.cell.eq("fn"), top_fp=current.top_fp,
            base_sigmoid=current.sigmoid, base_raw=current.raw,
            alert=pred.sigmoid >= r.THRESHOLD, actual_failure=current.actual_failure))
        if level == 3:
            ids = selected[selected.isin(Z.index)]
            phi, reference, err = x.tree_shap(bundle["model"], Z.loc[ids], pred.loc[ids])
            if abs(base-reference) > x.TOL:
                raise ValueError("Changed TreeSHAP base")
            maxerr = max(maxerr, err)
            previous = old.loc[ids, ["phi_"+n for n in x.NAMES]].to_numpy()
            change = r.shap_diff(previous, phi)
            effects.append(pd.DataFrame(change, index=ids).assign(
                **fields, initial_fn=current.loc[ids].cell.eq("fn"), top_fp=current.loc[ids].top_fp,
                raw_delta=pred.loc[ids].raw-current.loc[ids].raw, max_error=err))
    scenarios, review = pd.DataFrame(results), pd.DataFrame(reviews)
    attribution, paired = pd.concat(effects), pd.concat(pairs)
    excluded = pd.concat(exclusions) if exclusions else pd.DataFrame(columns=["scenario", "reason"])
    for name, frame in [("scenarios", scenarios), ("reviews", review)]:
        frame.to_csv(out / (name+".csv"), index=False)
    for name, frame in [("shap", attribution), ("paired", paired), ("exclusions", excluded)]:
        frame.to_csv(out / (name+".csv"), index_label="source_udi")
    ranking = scenarios[scenarios.family.isin(r.NUM)].groupby("family").mean(numeric_only=True)
    ranking.sort_values("sigmoid_mean", ascending=False).to_csv(out / "ranking.csv")
    report = dict(status=bundle["status"], test_loaded=False, fits=0, errors=errors,
                  threshold=r.THRESHOLD, fixed_distance=r.BOUNDARY, reference=base,
                  max_additivity_error=maxerr, shap_rows=len(attribution), paired_rows=len(paired),
                  exclusions=excluded.reason.value_counts().to_dict(),
                  rankings=ranking.sigmoid_mean.sort_values(ascending=False).to_dict(),
                  scenarios=results, reviews=reviews)
    write_json(out / "report.json", report)
    draw(out, scenarios, review, attribution, paired)
    validate(out)
    if r.verify_cd() != cd or x.check_inputs()["sources"] != x.cm.sources():
        raise ValueError("Historical evidence changed")
    paths = [*Path(__file__).parent.glob("*.py"), PROJECT_ROOT / "pyproject.toml",
             PROJECT_ROOT / "uv.lock", *PROTOCOL.parent.glob("*protocol.md"),
             PROJECT_ROOT / "tests/prediction/test_ai4i_robustness.py"]
    write_json(out / "provenance.json", dict(
        utc=stamp, candidate=x.MODEL, task_b=x.MANIFEST, task_cd=r.DIGEST, validation=x.META_HASH,
        sources=bundle["sources"], versions=bundle["versions"], analysis=cd["analysis"],
        protocol=PROTOCOL.read_text(encoding="utf8"), scales=r.SCALES.tolist(),
        scenarios=list(r.scenarios()), threshold=r.THRESHOLD, fixed_distance=r.BOUNDARY,
        shap_atol=x.TOL, score_atol=x.cm.ATOL, rtol=0, seed=42,
        git_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT,
                                         text=True).strip(),
        code_sha256={p.relative_to(PROJECT_ROOT).as_posix(): sha256_file(p) for p in paths},
        output_sha256={p.name: sha256_file(p) for p in out.iterdir() if p.is_file()}))
    print("Verified", sha256_file(out / "provenance.json"))
    return out


if __name__ == "__main__":
    sys.addaudithook(protect_files)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorize-e", action="store_true", required=True)
    run(parser.parse_args().authorize_e)
