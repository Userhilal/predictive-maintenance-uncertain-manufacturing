"""Aggregate, non-identifying Validation plots."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np

from .uncertainty import BUDGETS, THRESHOLD

LABELS = {"entropy": "Entropie", "dispersion": "Dispersion des arbres",
          "distance": "Distance au seuil", "random": "Aléatoire (espérance)"}
COLORS = ["#00776f", "#bd4a19", "#465ab3", "#606977"]


def figures(out, scores, metrics):
    folder = out / "figures"
    folder.mkdir()
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.titleweight": "bold"})

    def save(fig, name):
        fig.text(.01, .01, "AI4I   /   Validation exploratoire   •   1 497 cas, 50 pannes   •   seuil 0,16",
                 fontsize=9, color="#465567")
        fig.tight_layout(rect=(0, .05, 1, 1))
        fig.savefig(folder / (name + ".png"), dpi=170)
        plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    for y, ax in enumerate(axes):
        x = scores.sigmoid[scores.actual_failure == y]
        ax.hist(x, bins=np.linspace(0, 1, 51), color=COLORS[y], edgecolor="white", log=y == 0)
        ax.axvline(THRESHOLD, ls="--", color="#282c3d")
        ax.set(title=("Normales" if y == 0 else "Pannes") + f" (n = {len(x)})",
               ylabel="Effectif" if y else "Effectif (log)", xlim=(0, 1))
    axes[1].set_xlabel("Probabilité calibrée")
    save(fig, "01_probability")

    groups = ["tn", "tp", "fp", "fn"]
    for i, key in enumerate(("entropy", "dispersion", "distance"), 2):
        fig, ax = plt.subplots(figsize=(8, 5))
        series = [scores.loc[scores.cell == g, key] for g in groups]
        ax.boxplot(series, tick_labels=[f"{g.upper()} (n={len(s)})" for g, s in zip(groups, series)],
                   showfliers=False, medianprops={"color": "black", "linewidth": 2})
        for j, s in enumerate(series, 1):
            ax.scatter(j + .17*np.sin(np.arange(len(s))*2.4), s,
                       s=12, alpha=.35 if j == 1 else .75, color=COLORS[j-1])
        ax.set(title=LABELS[key] + " par décision initiale", ylabel=LABELS[key])
        save(fig, f"0{i}_{key}")

    fig, ax = plt.subplots(figsize=(8, 5))
    for g, color in zip(groups, COLORS):
        part = scores[scores.cell == g]
        ax.scatter(part.entropy, part.dispersion, s=18 if g != "fn" else 55,
                   alpha=.35 if g == "tn" else .9, label=g.upper(), color=color,
                   marker="X" if g == "fn" else "o")
    ax.set(title="Ambiguïté prédictive et désaccord des arbres",
           xlabel="Entropie normalisée", ylabel="Écart-type brut des arbres")
    ax.legend()
    save(fig, "05_relation")

    for name, col, title, ylabel in [
        ("06_risk", "risk", "Erreurs parmi les décisions automatiques", "Risque sélectif"),
        ("07_misses", "auto_fn", "Pannes manquées automatiquement", "Faux négatifs restants"),
        ("08_detection", "auto_tp", "Pannes détectées automatiquement", "Vrais positifs conservés"),
    ]:
        fig, ax = plt.subplots(figsize=(10, 5))
        for (method, label), color, marker in zip(LABELS.items(), COLORS, "os^x"):
            m = metrics[metrics.method == method]
            x = m.coverage if col == "risk" else m.pending
            ax.plot(x, m[col], marker=marker, color=color, label=label,
                    ls="--" if method == "random" else "-", markerfacecolor="none")
        if col == "risk":
            ax.xaxis.set_major_formatter(PercentFormatter(1))
            ax.yaxis.set_major_formatter(PercentFormatter(1))
            ax.set_xlabel("Couverture automatique réelle")
        else:
            ax.set_xticks([len(scores)*b//100 for b in BUDGETS])
            ax.set_xlabel("Décisions en attente de revue")
        ax.set(title=title, ylabel=ylabel, ylim=(0, None))
        ax.grid(axis="y", alpha=.2)
        ax.legend(loc="center left", bbox_to_anchor=(1, .5), frameon=False)
        save(fig, name)
