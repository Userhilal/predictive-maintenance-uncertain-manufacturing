"""Local, traceable output from fixed G probabilities. No source access."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve, roc_curve

from .academic_freeze import decisions
from .calibrate_random_forest import reliability_bins
from .evaluate_uncertainty import write_json
from .feature_contract import sha256_file
from .final_metrics import bootstrap, check_arrays, point, SEED, REPLICATES, MIN_VALID

CONTROL = "G1_VALIDATION_SOFTWARE_CONTROL_NOT_FINAL"
FINAL = "G2_FINAL_SINGLE_ASSESSMENT"


def curves(y, p):
    if np.unique(y).size < 2:
        return {}
    precision, recall, _ = precision_recall_curve(y, p)
    fpr, tpr, _ = roc_curve(y, p, drop_intermediate=False)
    return {"pr": {"recall": recall.tolist(), "precision": precision.tolist()},
            "roc": {"fpr": fpr.tolist(), "tpr": tpr.tolist()}}


def figures(folder, report):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def save(fig, name):
        fig.text(.02, .02, report["scope"], fontsize=9)
        fig.tight_layout(rect=(0, .06, 1, 1))
        fig.savefig(folder / (name+".png"), dpi=220)
        plt.close(fig)

    for key, first, second, title, xlabel, ylabel in [
        ("pr", "recall", "precision", "Précision et rappel", "Rappel", "Précision"),
        ("roc", "fpr", "tpr", "Courbe ROC", "Taux de faux positifs", "Taux de vrais positifs"),
    ]:
        fig, ax = plt.subplots(figsize=(7, 5))
        data = report["curves"].get(key)
        if data:
            if key == "roc":
                ax.plot([0, 1], [0, 1], "--", color="grey")
                ax.plot(data[first], data[second], color="#087b78")
            else:
                ax.step(data[first], data[second], where="post", color="#087b78")
        else:
            ax.text(.5, .5, "Une seule classe • courbe indéfinie", ha="center")
        ax.set(xlim=(-.01, 1.01), ylim=(-.01, 1.01), title=title, xlabel=xlabel, ylabel=ylabel)
        save(fig, key)

    fig, (ax, tab) = plt.subplots(1, 2, figsize=(11, 5))
    bins = report["calibration"]
    ax.plot([0, 1], [0, 1], "--", color="grey")
    ax.plot([b["mean_probability"] for b in bins], [b["observed_fraction"] for b in bins],
            "o-", color="#087b78")
    ax.set(xlabel="Probabilité moyenne", ylabel="Fréquence observée", title="Calibration")
    tab.axis("off")
    table = tab.table(cellText=[[b["count"], b["failures"], f'{b["mean_probability"]:.5f}',
                                 f'{b["observed_fraction"]:.5f}'] for b in bins],
                      colLabels=["Effectif", "Pannes", "Prédit", "Observé"], loc="center")
    table.scale(1, 1.6)
    save(fig, "calibration")

    fig, axes = plt.subplots(1, 2, figsize=(10, 5))
    for ax, key, title in zip(axes, ["binary_matrix", "automatic_matrix"],
                              ["Classification principale", "Décisions hors revue"]):
        cells = np.asarray(report["counts"][key])
        ax.imshow(cells, cmap="Blues", vmin=0, vmax=max(cells.max(), 1))
        for (i, j), n in np.ndenumerate(cells):
            ax.text(j, i, str(n), ha="center", va="center", fontsize=16,
                    color="white" if n > cells.max()*.6 else "black")
        ax.set(xticks=[0, 1], yticks=[0, 1], xlabel="Prédit", ylabel="Observé", title=title)
    save(fig, "confusion")


def render(folder, scope, ids, y, p, provenance):
    folder = Path(folder)
    if scope not in (CONTROL, FINAL) or any(folder.iterdir()):
        raise ValueError("Invalid scope or nonempty destination")
    y, p = check_arrays(y, p)
    ids = np.asarray(ids)
    if ids.shape != p.shape or ids.dtype.kind not in "iu" or len(np.unique(ids)) != len(y):
        raise ValueError("Invalid row alignment")
    counts, rates = point(y, p)
    binary, policy = decisions(p)
    pd.DataFrame(dict(udi=ids, label=y, p_cal=p, binary=binary.astype(int),
                      complementary=policy)).to_csv(folder / "private.csv", index=False, mode="x")
    report = dict(scope=scope, counts=counts, rates=rates, curves=curves(y, p),
                  calibration=reliability_bins(y, p), bootstrap=bootstrap(y, p))
    write_json(folder / "metrics.json", report)
    figures(folder, report)
    lines = ["# "+scope, "", "AI4I • benchmark synthétique. Les revues restent en attente.",
             "Un intervalle dégénéré ne démontre pas un risque nul. Les intervalles sont "
             "conditionnels aux effectifs des classes et aux prédictions figées.", "",
             "| Mesure | Valeur | Borne basse | Borne haute | Valides | Invalides | Motif |",
             "|---|---:|---:|---:|---:|---:|---|"]
    for k, value in rates.items():
        ci = report["bootstrap"]["intervals"].get(k, {"reason": "unsupported_single_class"})
        vals = [value, ci.get("lower"), ci.get("upper"), ci.get("valid"), ci.get("invalid"), ci["reason"]]
        lines.append("| "+k+" | "+" | ".join("—" if v is None else str(v) for v in vals)+" |")
    lines += ["", "## Effectifs", "", "Ordre des matrices TN, FP puis FN, TP.", ""]
    lines += [f"- {k} = {v}" for k, v in counts.items()]
    (folder / "aggregate.md").write_text("\n".join(lines)+"\n", encoding="utf8")
    write_json(folder / "provenance.json", dict(scope=scope, evidence=provenance, seed=SEED,
               replicates=REPLICATES, minimum_valid=MIN_VALID,
               outputs={file.name: sha256_file(file) for file in folder.iterdir()}))
    verify_report(folder)
    return report


def verify_report(folder):
    from PIL import Image
    manifest = json.loads((folder / "provenance.json").read_bytes())
    names = {"metrics.json", "aggregate.md", "private.csv", "roc.png", "pr.png",
             "calibration.png", "confusion.png"}
    if set(manifest["outputs"]) != names or {f.name for f in folder.iterdir()} != names | {"provenance.json"}:
        raise ValueError("Report inventory")
    for name in names:
        path = folder / name
        if path.is_symlink() or sha256_file(path) != manifest["outputs"][name]:
            raise ValueError("Report digest")
        if path.suffix == ".png":
            with Image.open(path) as im:
                im.verify()
    data = json.loads((folder / "metrics.json").read_bytes())
    if data["scope"] != manifest["scope"] or sum(g["count"] for g in data["calibration"]) != data["counts"]["n"]:
        raise ValueError("Report inconsistency")
