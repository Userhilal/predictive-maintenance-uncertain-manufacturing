"""Verify the completed training run before producing a separate local report."""
import argparse
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import precision_recall_curve, roc_curve

from . import loader as L
from .metrics import metrics

FILES = {"protocol.md", "configuration.json", "loader.json", "alignment.json",
         "metrics.json", "holdout.csv", "Dummy.joblib", "HGB.joblib"}
GROUPS = {"raw": "Par relevé", "vehicle": "Pondération par véhicule"}
COLORS = {"Dummy": "#9c4c10", "HGB": "#006879"}
HASH = L.s3.index.sha256_file


def authenticate(root, digest):
    manifest = root / "training_manifest.json"
    L.s3.regular(manifest)
    L.require(HASH(manifest) == digest, "Training manifest")
    record = json.loads(manifest.read_bytes())
    L.require(record["utc"] == root.name and set(record["outputs"]) == FILES, "Run scope")
    for name in sorted(FILES):
        p = root / name
        L.s3.regular(p)
        L.require(HASH(p) == record["outputs"][name], name)
    config = json.loads((root / "configuration.json").read_bytes())
    L.require(config["base_s3"] == L.PIN and
              config["status"] == "DEVELOPMENT_CANDIDATES_NOT_FROZEN", "Provenance")
    for name in ("loader.py", "metrics.py", "run.py"):
        p = Path(__file__).resolve().with_name(name)
        L.require(config["code"][p.relative_to(L.ROOT).as_posix()] == HASH(p), name)
    L.require(config["code"]["docs/modeling/scania_s4_protocol.md"] ==
              record["outputs"]["protocol.md"], "Protocol drift")
    return record


def predictions(root):
    with (root / "holdout.csv").open(encoding="utf8", newline="") as f:
        r = csv.reader(f)
        L.require(next(r) == ["vehicle_id", "time_step", "original_csv_row",
                              "observation_index", "y", "weight", "Dummy", "HGB"], "Schema")
        ids = []
        matrix = np.empty((182063, 4))
        previous = 1
        for i, row in enumerate(r):
            L.require(len(row) == 8 and int(row[2]) > previous, "Rank")
            previous = int(row[2])
            ids.append(row[0])
            matrix[i] = row[4:]
    L.require(len(ids) == len(matrix) and len(set(ids)) == 4680
              and all(L.s3.manifest.vehicle_partition(v) == L.HOLD for v in set(ids)),
              "Holdout vehicles")
    y, w, dummy, hgb = matrix.T.copy()
    L.require(set(np.unique(y)) == {0, 1} and sum(y) == 5037
              and np.array_equal(w, L.weights(ids)[0]), "Holdout outcomes or weights")
    return y.astype(np.uint8), {"raw": None, "vehicle": w}, {"Dummy": dummy, "HGB": hgb}


def figure(rows, cols, title):
    fig, axes = plt.subplots(rows, cols, figsize=(12, 4.8*rows), squeeze=False,
                             layout="constrained")
    fig.suptitle("SCANIA  /  Holdout interne   •   " + title, fontsize=15, weight="bold")
    for ax in axes.flat:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=.17)
        ax.set_axisbelow(True)
    return fig, axes


def export(fig, out, name):
    with (out / name).open("xb") as f:
        fig.savefig(f, format="png", dpi=300)
    plt.close(fig)


def plots(out, results, y, weights, scores):
    for pr in (True, False):
        fig, axes = figure(1, 2, "Précision et rappel" if pr else "Courbes ROC")
        for ax, (key, title) in zip(axes[0], GROUPS.items()):
            for model, p in scores.items():
                if pr:
                    precision, recall, _ = precision_recall_curve(y, p, sample_weight=weights[key])
                    ax.step(recall, precision, where="post", color=COLORS[model],
                            label=f"{model}   AP {results[model][key]['AP']:.4f}")
                else:
                    x, z, _ = roc_curve(y, p, sample_weight=weights[key])
                    ax.plot(x, z, color=COLORS[model],
                            label=f"{model}   AUC {results[model][key]['AUC']:.4f}")
            ax.set(title=title, xlim=(0, 1), ylim=(0, 1.02),
                   xlabel="Rappel" if pr else "Taux de faux positifs",
                   ylabel="Précision" if pr else "Taux de vrais positifs")
            ax.legend()
        export(fig, out, "precision_recall.png" if pr else "roc.png")
    fig, axes = figure(2, 2, "Scores par classe réelle")
    for row, (key, title) in zip(axes, GROUPS.items()):
        for ax, (model, p) in zip(row, scores.items()):
            for v, color in enumerate(["#234d7c", "#b94716"]):
                idx = y == v
                w = weights[key]
                values, edges = np.histogram(p[idx], bins=50, range=(0, 1),
                                             weights=w[idx] if w is not None else None)
                ax.stairs(values / values.sum(), edges, color=color, lw=2 if v else 4,
                          linestyle="--" if v else "-", label=f"Classe {v}")
            ax.set(yscale="log", ylim=(1e-7, 2), xlabel="Score brut de réparation",
                   ylabel="Part dans la classe (log)", title=f"{model} · {title}")
            ax.legend()
    export(fig, out, "scores.png")
    fig, axes = figure(2, 2, "Décisions au seuil descriptif de 0,5")
    for row, (key, title) in zip(axes, GROUPS.items()):
        for ax, model in zip(row, scores):
            mat = np.array(results[model][key]["confusion"])
            ratio = mat / mat.sum(axis=1, keepdims=True)
            ax.grid(False)
            ax.imshow(ratio, cmap="Blues", vmin=0, vmax=1, aspect="auto")
            for (i, j), r in np.ndenumerate(ratio):
                count = f"{mat[i,j]:,.2f}" if key == "vehicle" else str(mat[i,j])
                ax.text(j, i, f"{count}\n{r:.2%}", ha="center", va="center", size=13,
                        color="white" if r > .55 else "#142434")
            unit = "masse pondérée" if key == "vehicle" else "effectif brut"
            ax.set(title=f"{model} · {unit} et % ligne", xticks=[0, 1], yticks=[0, 1],
                   xlabel="Prédiction", ylabel="Classe réelle")
    export(fig, out, "confusion.png")
    fig, axes = figure(1, 2, "Classement et pertes")
    for ax, (key, title) in zip(axes[0], GROUPS.items()):
        names = ["AP", "AUC", "Brier", "LogLoss"]
        for offset, model in zip([-.18, .18], scores):
            bars = ax.bar(np.arange(4)+offset, [results[model][key][k] for k in names],
                          width=.35, color=COLORS[model], label=model)
            ax.bar_label(bars, fmt="%.4f", fontsize=9)
        ax.set(title=title, xticks=np.arange(4), xticklabels=["AP ↑", "ROC-AUC ↑", "Brier ↓",
               "Log loss ↓"], ylim=(0, 1.1))
        ax.legend()
    export(fig, out, "comparison.png")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stamp")
    parser.add_argument("digest")
    args = parser.parse_args()
    L.require(re.fullmatch(r"[0-9]{8}T[0-9]{12}Z", args.stamp), "Run stamp")
    root = L.DATA / "processed/scania_s4_v1" / args.stamp
    L.s3.regular(root)
    sys.addaudithook(L.guard(root))
    run = authenticate(root, args.digest)
    results = json.loads((root / "metrics.json").read_bytes())
    y, weights, scores = predictions(root)
    summary = json.loads((root / "loader.json").read_bytes())["cohorts"]
    L.require(np.all(scores["Dummy"] == summary[L.FIT]["prevalence"]), "Prior")
    lines = ["# SCANIA S4 — Holdout interne", "",
             "Risque de première réparation enregistrée dans les 48 unités suivantes.",
             "182 063 points connus pour 4 680 des 4 681 véhicules. Aucune validation indépendante.",
             "Seuil descriptif 0,5. Les matrices sont ordonnées [[TN, FP], [FN, TP]].",
             "La pondération donne une masse totale de un par véhicule admissible.",
             "UNKNOWN exclus de la supervision. Une censure informative peut biaiser le risque.",
             "Les scores instantanés ne modélisent pas explicitement les évolutions du véhicule.",
             "BLOCKED_TASK_TARGET_MISMATCH maintenu. Test verrouillé.", ""]
    for k, w in weights.items():
        lines += ["## " + GROUPS[k], "", "| Mesure | Dummy | HGB |", "|---|---:|---:|"]
        for m, p in scores.items():
            L.require(metrics(y, p, w) == results[m][k], "Metric reproduction")
        for metric in results["Dummy"][k]:
            values = [results[m][k][metric] for m in scores]
            lines.append(f"| {metric} | {values[0]} | {values[1]} |")
        lines.append("")
    delta = results["HGB"]["vehicle"]["AP"] - results["Dummy"]["vehicle"]["AP"]
    lines.extend([f"Différence d’AP pondérée HGB moins Dummy {delta:+.8f}.",
                  "La comparaison décrit le classement des points observables du holdout.",
                  "Un même événement peut générer plusieurs points positifs.",
                  "La sensibilité par relevé ne mesure donc pas le taux de véhicules alertés.",
                  "Les probabilités sont brutes et le seuil ne constitue pas une décision industrielle.",
                  "Aucun coût ordinal ni intervalle de généralisation n’est estimé."])
    out = root / datetime.now(timezone.utc).strftime("report_%Y%m%dT%H%M%S%fZ")
    out.mkdir()
    plots(out, results, y, weights, scores)
    with (out / "report.md").open("x", encoding="utf8") as f:
        f.write("\n".join(lines).replace("None", "indéfini"))
    files = {p.name: HASH(p) for p in out.iterdir()}
    L.require(len(files) == 6, "Report files")
    manifest = L.s3.save(out / "provenance.json", dict(training_manifest=args.digest,
        training_outputs=run["outputs"], report_code=HASH(Path(__file__)), outputs=files))
    print(out, HASH(manifest))


if __name__ == "__main__":
    main()
