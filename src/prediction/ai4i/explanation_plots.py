"""Local-only AI4I figures. Numerical inputs are retained alongside plots."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shap

from .explainability import NAMES, GROUPS, PHYSICAL, SEED

LABELS = ["Type H", "Type L", "Type M", "Air (K)", "Processus (K)",
          "Vitesse (tr/min)", "Couple (Nm)", "Usure (min)"]
SHORT = ["Type", "Air", "Processus", "Vitesse", "Couple", "Usure"]
BLUE, RED, DARK = "#136c91", "#c64732", "#182d43"


def save(fig, path):
    fig.savefig(path, dpi=280, bbox_inches="tight", pad_inches=.22, facecolor="white")
    plt.close(fig)


def draw(out, cases, effects, base, grouped, repeats, selected):
    folder = out / "figures"
    folder.mkdir()
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "text.color": DARK})
    mean = effects.abs().mean().to_numpy()
    order = np.argsort(mean)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(np.array(LABELS)[order], mean[order], color=BLUE)
    ax.set(title="AI4I   /   Importance SHAP globale sur Validation",
           xlabel="Contribution absolue moyenne à la probabilité brute de panne")
    save(fig, folder / "01_shap.png")

    data = np.column_stack([(cases.Type == k).astype(int) for k in NAMES[:3]]
                           + [cases[k] for k in PHYSICAL])
    np.random.seed(SEED)
    explanation = shap.Explanation(values=effects.to_numpy().copy(),
                                   base_values=np.full(len(data), base),
                                   data=data, feature_names=LABELS)
    ax = shap.plots.beeswarm(explanation, max_display=8, show=False, plot_size=(10, 6),
                             color_bar_label="Valeur de la variable")
    ax.set_xlabel("Contribution SHAP à la probabilité brute de panne")
    ax.set_title("AI4I   /   Distribution des contributions sur Validation")
    save(ax.figure, folder / "02_beeswarm.png")

    fig, axes = plt.subplots(1, 4, figsize=(15, 5), sharey=True)
    for ax, key, title in zip(axes, ["mdi", "ap_drop", "brier_rise", "shap"],
                              ["MDI", "Baisse AP", "Hausse Brier", "SHAP absolu moyen"]):
        vals = grouped.loc[GROUPS, key].to_numpy()
        ax.barh(SHORT, vals, color=BLUE)
        ax.set_title(title)
        ax.axvline(0, color=DARK, lw=.7)
        ax.grid(axis="x", alpha=.2)
        ax.tick_params(axis="x", labelrotation=25)
    fig.suptitle("AI4I   /   Comparaison par groupe • échelles distinctes", fontsize=15)
    fig.tight_layout()
    save(fig, folder / "03_methods.png")

    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, key, label in zip(axes, ["ap_drop", "brier_rise"], ["Baisse AP", "Hausse Brier calibré"]):
        samples = [repeats.loc[repeats.group == g, key] for g in GROUPS]
        ax.boxplot(samples, tick_labels=SHORT, orientation="horizontal", showfliers=False)
        for j, x in enumerate(samples, 1):
            ax.scatter(x, j+.12*np.sin(np.arange(len(x))*2.4), s=9, color=BLUE, alpha=.65)
        ax.axvline(0, color=RED, ls="--", lw=1)
        ax.set_xlabel(label)
    fig.suptitle("AI4I   /   Dispersion des 30 permutations sur Validation")
    fig.tight_layout()
    save(fig, folder / "04_permutation.png")

    fig, axes = plt.subplots(2, 3, figsize=(14, 8))
    for j, ax in enumerate(axes.ravel()[:5], 3):
        for cell, color in zip(["tn", "tp", "fp", "fn"], ["#859aaa", BLUE, "#d59524", RED]):
            mask = cases.cell.eq(cell)
            ax.scatter(data[mask, j], effects.loc[mask, NAMES[j]], label=cell.upper(),
                       s=10 if cell == "tn" else 24, color=color, alpha=.35 if cell == "tn" else .85)
        ax.axhline(0, lw=.7, color=DARK)
        ax.set(xlabel=LABELS[j], ylabel="SHAP • RF brut")
    axes[1, 2].axis("off")
    axes[1, 2].legend(*axes[0, 0].get_legend_handles_labels(), loc="center", frameon=False)
    fig.suptitle("AI4I   /   Contributions selon les mesures physiques")
    fig.tight_layout()
    save(fig, folder / "05_effects.png")

    for uid in selected:
        i = cases.index.get_loc(uid)
        row = cases.iloc[i]
        phi = effects.iloc[i].to_numpy()
        idx = np.argsort(-np.abs(phi))
        fig, ax = plt.subplots(figsize=(10, 6))
        end = base
        for line, j in enumerate(idx):
            ax.barh(line, phi[j], left=end, color=RED if phi[j] > 0 else BLUE, height=.66)
            end += phi[j]
            ax.text(end, line, f" {phi[j]:+.4f} " if phi[j] else " 0 ",
                    ha="left" if phi[j] >= 0 else "right", va="center", fontsize=10)
            if line < 7:
                ax.plot([end]*2, [line+.33, line+.67], color=DARK, lw=.8)
        ax.margins(x=.25)
        ax.axvline(base, color=DARK, ls="--", lw=1)
        ax.set_yticks(range(8), [f"{LABELS[j]} = {data[i,j]:.6g}" for j in idx])
        ax.invert_yaxis()
        ax.set_xlabel("Probabilité RF brute • rouge = hausse, bleu = baisse")
        ax.set_title(f"UDI {uid}   /   {row.cell.upper()}   /   Base {base:.4f} → RF {row.raw:.4f}"
                     + f"   /   Après Sigmoid {row.sigmoid:.4f}", pad=18)
        fig.tight_layout()
        save(fig, folder / f"case_{uid}.png")
