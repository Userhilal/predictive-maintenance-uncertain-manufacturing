"""Aggregate and owner-local sensitivity figures."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from .robustness import FAMILIES, THRESHOLD

LABELS = ["Vitesse", "Couple", "Usure", "Air", "Processus", "T° communes", "Vitesse / couple", "Bruit"]
LEVELS = ["−1", "+1", "−2", "+2", "−3", "+3", "Mixte"]


def save(fig, out, name):
    fig.tight_layout(rect=(0, .06, 1, .96))
    fig.text(.02, .02, "AI4I   /   Validation • écarts de mesure hypothétiques • seuil 0,16",
             fontsize=10, color="#35455b")
    fig.savefig(out / (name+".png"), dpi=250, bbox_inches="tight")
    plt.close(fig)


def grid(ax, frame, key, title, scale=1, digits=2):
    matrix = np.full((8, 7), np.nan)
    for row in frame.to_dict("records"):
        i = (FAMILIES+["Jitter"]).index(row["family"])
        j = 6 if not row["sign"] else 2*(row["level"]-1)+int(row["sign"] > 0)
        matrix[i, j] = row[key]*scale
    image = ax.imshow(matrix, aspect="auto", cmap="YlGnBu", vmin=0)
    for i, j in zip(*np.where(np.isfinite(matrix))):
        value = matrix[i, j]
        ax.text(j, i, f"{value:.{digits}f}", ha="center", va="center", fontsize=9,
                color="white" if image.norm(value) > .57 else "#101c31")
    ax.set(xticks=range(7), xticklabels=LEVELS, yticks=range(8), yticklabels=LABELS,
           xlabel="Sens et niveau de perturbation", title=title)
    ax.spines[:].set_visible(False)


def draw(out, scenarios, review, attribution, paired):
    plt.rcParams.update({"font.size": 10, "axes.titleweight": "bold",
                         "axes.spines.top": False, "axes.spines.right": False})
    for name, specs in [
        ("01_scores", [("sigmoid_mean", "Écart absolu moyen • Sigmoid (points de %)", 100, 3),
                       ("sigmoid_p95", "95e percentile • Sigmoid (points de %)", 100, 3)]),
        ("02_flips", [("rate", "Décisions modifiées (%)", 100, 2),
                      ("up", "Normal → alerte", 1, 0), ("down", "Alerte → normal", 1, 0)]),
        ("03_errors", [("fn", "Pannes manquées avant revue", 1, 0),
                       ("fp", "Fausses alertes avant revue", 1, 0)]),
        ("04_uncertainty", [(k+"_mean", "Écart moyen absolu • "+label, 1, 4)
                            for k, label in zip(["entropy", "dispersion", "distance"],
                                                ["entropie", "écart-type", "distance"])])
    ]:
        fig, axes = plt.subplots(1, len(specs), figsize=(7*len(specs), 6))
        for ax, spec in zip(axes, specs):
            grid(ax, scenarios, *spec)
        save(fig, out, name)

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    for j, policy in enumerate(["batch", "fixed"]):
        frame = review.loc[review.policy == policy]
        grid(axes[0, j], frame, "jaccard", "Jaccard • "+["lot de 149", "frontière fixe"][j], digits=3)
        grid(axes[1, j], frame, ["auto_fn", "pending"][j],
             ["Lot de 149 • pannes manquées automatiquement", "Frontière fixe • charge de revue"][j],
             digits=0)
    save(fig, out, "05_review")

    data = attribution.groupby(["family", "sign"]).mean(numeric_only=True)
    fig, axes = plt.subplots(1, 3, figsize=(14, 5.5))
    for ax, key, title in zip(axes, ["l1", "dominant", "exact"],
                              ["Variation L1 moyenne", "Premier facteur conservé", "Top 3 dans le même ordre"]):
        for sign, color in [(-1, "#197e83"), (1, "#ba502e")]:
            ax.barh(np.arange(7)+sign*.18, [data.loc[(g, sign), key] for g in FAMILIES],
                    height=.35, color=color, label=f"{sign*3:+d}")
        ax.set_yticks(range(7), LABELS[:7])
        ax.set_title(title)
        ax.legend()
    fig.suptitle("TreeSHAP • RF brut • perturbations fortes sur les cas sélectionnés")
    save(fig, out, "06_shap")

    for tag, name, title in [("initial_fn", "07_fn", "Neuf pannes manquées"),
                             ("top_fp", "08_fp", "Cinq fausses alertes prioritaires")]:
        sub = paired[paired[tag]].reset_index()
        grouped = sub.groupby("source_udi")
        table = grouped.sigmoid.agg(["min", "max"])
        table["base"] = grouped.base_sigmoid.first()
        table["batch"] = grouped.batch.sum()
        table["fixed"] = grouped.fixed.sum()
        table = table.sort_values("base")
        y = np.arange(len(table))
        fig, (left, right) = plt.subplots(1, 2, figsize=(13, 5.8), sharey=True)
        left.hlines(y, table["min"], table["max"], lw=4, color="#197e83", label="Étendue")
        left.scatter(table.base, y, color="#10233c", zorder=4, label="Original")
        left.axvline(THRESHOLD, color="#ba502e", ls="--", label="Seuil")
        left.set(yticks=y, yticklabels=table.index.astype(str), ylabel="UDI • usage local",
                 xlabel="Probabilité calibrée", title="Étendue sur les scénarios valides")
        left.legend(loc="lower left", bbox_to_anchor=(0, 1.08), ncol=3)
        right.barh(y-.18, table.batch, height=.35, color="#197e83", label="Lot de 149")
        right.barh(y+.18, table.fixed, height=.35, color="#ba502e", label="Frontière fixe")
        right.set(title=title, xlabel="Nombre de passages en revue", xlim=(0, 43))
        right.legend(loc="lower left", bbox_to_anchor=(0, 1.08), ncol=2)
        save(fig, out, name)
