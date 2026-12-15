"""Tasks C/D. No training entry point. All individual results stay local."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
from PIL import Image

from . import explainability as x
from .evaluate_uncertainty import protect_files, write_json
from .feature_contract import PROJECT_ROOT, sha256_file

PROTOCOL = PROJECT_ROOT / "docs/modeling/ai4i_step513_cd_protocol.md"


def summaries(model, phi, repeats):
    mdi = model.feature_importances_
    columns = pd.DataFrame(dict(mdi=mdi, shap=np.abs(phi).mean(axis=0)), index=x.NAMES)
    merged = np.column_stack([phi[:, :3].sum(axis=1), phi[:, 3:]])
    grouped = pd.DataFrame(dict(mdi=np.r_[mdi[:3].sum(), mdi[3:]],
                                shap=np.abs(merged).mean(axis=0)), index=x.GROUPS)
    for key in ["ap_drop", "brier_rise"]:
        summary = repeats.groupby("group")[key]
        grouped[key] = summary.mean()
        grouped[key+"_sd"] = summary.std(ddof=1)
        for q in [0, .25, .5, .75, 1]:
            grouped[key+f"_q{int(100*q)}"] = summary.quantile(q)
    return columns, grouped


def describe(out, cases, effects, selected, base):
    from .explanation_plots import LABELS
    cards = ["# Fiches locales de Validation", "",
             "Les contributions sont des variations de probabilité RF brute par rapport "
             "à la référence pondérée de l’arbre moyen. Sigmoid transforme le score total. "
             "Le seuil exploratoire est 0,16. Une revue reste en attente. "
             "Les mécanismes historiques servent uniquement à la lecture après prédiction.", ""]
    for uid, reasons in selected.items():
        row, values = cases.loc[uid], effects.loc[uid]
        flags = ", ".join(k for k in x.FLAGS if row[k]) or "aucun"
        def strongest(sign):
            ordered = (sign*values).sort_values(ascending=False)
            return ", ".join(f"{LABELS[x.NAMES.index(k)]} ({values[k]:+.4f})"
                             for k in ordered[ordered > 0].index[:3]) or "aucune"
        measures = ", ".join(f"{label} = {row[k]}" for label, k in zip(LABELS[3:], x.PHYSICAL))
        decision = "alerte" if row.alert else "sans alerte"
        review = "en attente" if row.pending_10 else "automatique"
        cards += [f"## UDI {uid} · {row.cell.upper()} · {', '.join(reasons)}", "",
                  f"Classe observée {row.actual_failure}. Mécanismes {flags}. Type {row.Type}. {measures}.", "",
                  f"RF {row.raw:.6f}, Sigmoid {row.sigmoid:.6f}, {decision}. "
                  f"Revue à 10 % — {review}. Entropie {row.entropy:.4f}, "
                  f"dispersion {row.dispersion:.4f}, distance {row.distance:.4f}.", "",
                  f"Principales hausses — {strongest(1)}. Principales baisses — {strongest(-1)}.", "",
                  f"Les hausses totalisent {values.clip(lower=0).sum():+.4f} et les baisses "
                  f"{values.clip(upper=0).sum():+.4f} autour de {base:.4f}. "
                  f"Seuls {100*row.tree_fraction_ge_half:.1f} % des arbres atteignent 0,5."
                  if row.tree_fraction_ge_half < .5 else
                  f"Les contributions déplacent le score de {values.sum():+.4f} autour de {base:.4f}. "
                  f"{100*row.tree_fraction_ge_half:.1f} % des arbres atteignent 0,5.",
                  "", "Ces associations décrivent la décision du modèle. Les mesures liées peuvent "
                  "partager une attribution et aucune cause mécanique n’est établie.", "",
                  f"![Cascade RF](figures/case_{uid}.png)", ""]
    (out / "cases.md").write_text("\n".join(cards), encoding="utf8")


def verify(out):
    report = json.loads((out / "report.json").read_bytes())
    local = pd.read_csv(out / "selected.csv")
    all_rows = pd.read_csv(out / "validation.csv")
    permutations = pd.read_csv(out / "permutations.csv")
    if (len(local) != report["selected"] or not local.source_udi.is_unique
            or len(all_rows) != 1497 or not all_rows.source_udi.is_unique
            or len(permutations) != 180 or len(local[local.cell.eq("fn")]) != 9
            or not np.isfinite(permutations[["ap_drop", "brier_rise"]]).all().all()
            or not np.allclose(all_rows.filter(regex="^phi_").sum(axis=1)+report["base"],
                               all_rows.raw, atol=x.TOL, rtol=0)):
        raise ValueError("Report inconsistency")
    images = list((out / "figures").glob("*.png"))
    if len(images) != 5 + len(local):
        raise ValueError("Missing figure")
    for image in images:
        with Image.open(image) as im:
            if min(im.size) < 1000:
                raise ValueError("Low resolution")
            im.verify()


def run(authorized=False):
    if authorized is not True:
        raise PermissionError("Explicit --authorize-cd required")
    from .explanation_plots import draw
    bundle, X, cases, errors = x.inputs()
    selected = x.select(cases)
    model = bundle["model"]
    phi, base, error = x.tree_shap(model, X, cases)
    effects = pd.DataFrame(phi, index=cases.index, columns=x.NAMES)
    print("SHAP verified", base, error, flush=True)
    repeats, baseline = x.permutations(bundle, X, cases)
    columns, grouped = summaries(model, phi, repeats)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = x.cm.OUTPUT_ROOT / ("task_cd_" + stamp)
    subprocess.run(["git", "check-ignore", "-q", str(out / "selected.csv")],
                   check=True, cwd=PROJECT_ROOT)
    out.mkdir(exist_ok=False)
    print(out, flush=True)
    rows = cases.join(effects.add_prefix("phi_"))
    local = rows.loc[list(selected)].copy()
    local["selection"] = ["+".join(tags) for tags in selected.values()]
    rows.to_csv(out / "validation.csv")
    local.to_csv(out / "selected.csv")
    columns.to_csv(out / "columns.csv", index_label="feature")
    grouped.to_csv(out / "groups.csv", index_label="group")
    repeats.to_csv(out / "permutations.csv", index=False)
    x.contrasts(cases, effects).to_csv(out / "quartiles.csv", index=False)
    masks = {group: cases.cell.eq(group) for group in ("fn", "fp", "tp", "tn")}
    masks.update(top_fp=cases.index.isin([i for i in selected if "fp" in selected[i]]),
                 high_sd=cases.index.isin([i for i in selected if "high_sd" in selected[i]]))
    masks.update({"fn_"+k: masks["fn"] & cases[k].eq(1) for k in x.FLAGS if
                  (masks["fn"] & cases[k].eq(1)).any()})
    means = []
    for name, mask in masks.items():
        means.append({"group": name, "n": int(mask.sum()),
                      **rows.loc[mask].mean(numeric_only=True).to_dict()})
    pd.DataFrame(means).to_csv(out / "cohorts.csv", index=False)
    fn_x = X.loc[masks["fn"].to_numpy()]
    top10 = cases[cases.cell == "fp"].nlargest(10, "sigmoid")
    z = X.set_axis(cases.index).loc[top10.index]
    write_json(out / "report.json", dict(
        base=base, max_additivity_error=error, max_score_errors=errors, baseline=baseline,
        selected=len(selected), rows=len(cases), test_loaded=False, fits=0,
        fn_z=fn_x.mean().to_dict(), fn_wear_gt_1_5=int((fn_x.iloc[:, 7] > 1.5).sum()),
        fp_top10_low_speed_high_torque=int(((z.iloc[:, 5] < 0) & (z.iloc[:, 6] > 0)).sum()),
        columns=columns.to_dict("index"), groups=grouped.to_dict("index")))
    describe(out, cases, effects, selected, base)
    draw(out, cases, effects, base, grouped, repeats, selected)
    verify(out)
    if x.check_inputs()["sources"] != x.cm.sources():
        raise ValueError("Changed sources")
    inputs = [*Path(__file__).parent.glob("*.py"), PROJECT_ROOT / "pyproject.toml",
              PROJECT_ROOT / "uv.lock", PROTOCOL]
    write_json(out / "provenance.json", dict(
        stamp=stamp, git_head=subprocess.check_output(["git", "rev-parse", "HEAD"],
        cwd=PROJECT_ROOT, text=True).strip(), candidate=x.MODEL, task_b_manifest=x.MANIFEST,
        task_b_directory=x.B.name, validation_meta=x.META_HASH, sources=bundle["sources"],
        status=bundle["status"], core=bundle["versions"], analysis={k: version(k) for k in
        ["shap", "numba", "llvmlite", "matplotlib", "pillow", "slicer", "tqdm"]},
        method=dict(class_index=1, output="raw RF probability", reference="tree_path_dependent",
                    shap_atol=x.TOL, scores_atol=x.cm.ATOL, rtol=0, seed=x.SEED,
                    repeats=x.REPEATS, joint_type=True, threshold=bundle["threshold"]),
        protocol=PROTOCOL.read_text(encoding="utf8"),
        code_sha256={f.relative_to(PROJECT_ROOT).as_posix(): sha256_file(f) for f in inputs},
        output_sha256={f.relative_to(out).as_posix(): sha256_file(f)
                       for f in out.rglob("*") if f.is_file()}))
    print("Complete", sha256_file(out / "provenance.json"))
    return out


if __name__ == "__main__":
    sys.addaudithook(protect_files)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorize-cd", action="store_true", required=True)
    run(parser.parse_args().authorize_cd)
