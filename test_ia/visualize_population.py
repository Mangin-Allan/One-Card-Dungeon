import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def plot_ga_generation(
    json_path: str | Path,
    save_path: str | Path | None = None,
    show: bool = True,
) -> None:
    """
    Visualise l'état d'une génération d'algorithme génétique (fitness, diversité et poids).

    Args:
        json_path: Chemin vers le fichier JSON (ex: 'population_gen_050.json').
        save_path: Chemin optionnel pour sauvegarder l'image (ex: 'gen_050.png').
        show: Affiche la fenêtre matplotlib si True.
    """
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    gen = data["generation"]
    pop_size = data["population_size"]
    dice_size = data["dice_vec_size"]
    best_fit = data["best_fitness"]
    mean_fit = data["mean_fitness"]

    # Tri par rang croissant par sécurité
    individuals = sorted(data["individuals"], key=lambda ind: ind["rank"])

    ranks = np.array([ind["rank"] for ind in individuals])
    fitnesses = np.array([ind["fitness"] for ind in individuals])
    all_weights = np.array([ind["weights"] for ind in individuals])  # Shape: (N, 54)

    best_ind = individuals[0]
    w_dices_best = np.array(best_ind["weights_dices"])
    w_action_best = np.array(best_ind["weights_action"])
    mean_weights = np.mean(all_weights, axis=0)

    # Configuration de la figure
    plt.style.use("seaborn-v0_8-darkgrid")
    fig = plt.figure(figsize=(15, 9), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.15])

    fig.suptitle(
        f"Analyse de la Génération {gen:03d} — Population : {len(individuals)}/{pop_size} | "
        f"Best Fitness : {best_fit:.2f} | Mean : {mean_fit:.2f}",
        fontsize=14,
        fontweight="bold",
    )

    # --- 1. Distribution de la Fitness par Rang ---
    ax_fit = fig.add_subplot(gs[0, 0])
    ax_fit.plot(ranks, fitnesses, marker="o", markersize=4, linewidth=1.8, color="#2563eb", label="Fitness individuelle")
    ax_fit.fill_between(ranks, fitnesses, np.min(fitnesses), color="#3b82f6", alpha=0.15)
    ax_fit.axhline(mean_fit, color="#f59e0b", linestyle="--", linewidth=1.5, label=f"Moyenne ({mean_fit:.1f})")
    ax_fit.axhline(best_fit, color="#10b981", linestyle=":", linewidth=1.5, label=f"Meilleur ({best_fit:.1f})")
    ax_fit.set_title("Distribution des scores de Fitness (par rang)", fontweight="bold")
    ax_fit.set_xlabel("Rang de l'individu")
    ax_fit.set_ylabel("Fitness")
    ax_fit.legend(loc="upper right")

    # --- 2. Heatmap des Génomes (Convergence vs Diversité) ---
    ax_heat = fig.add_subplot(gs[0, 1])
    im = ax_heat.imshow(
        all_weights,
        aspect="auto",
        cmap="coolwarm",
        vmin=-1.0,
        vmax=1.0,
        interpolation="nearest",
    )
    # Séparation visuelle entre weights_dices et weights_action
    ax_heat.axvline(dice_size - 0.5, color="black", linestyle="--", linewidth=1.8)
    ax_heat.text(dice_size / 2 - 0.5, -1.5, "Dés", ha="center", va="bottom", fontweight="bold", fontsize=9)
    ax_heat.text(
        dice_size + (all_weights.shape[1] - dice_size) / 2 - 0.5,
        -1.5,
        "Actions",
        ha="center",
        va="bottom",
        fontweight="bold",
        fontsize=9,
    )
    ax_heat.set_title("Carte thermique des poids (Convergence génétique)", fontweight="bold")
    ax_heat.set_xlabel("Index du gène (0 → 53)")
    ax_heat.set_ylabel("Individus (Rang 1 en haut)")
    cbar = fig.colorbar(im, ax=ax_heat, pad=0.02)
    cbar.set_label("Valeur du poids [-1, 1]")

    # --- 3. Poids de la meilleure solution (Dés vs Actions) ---
    ax_best = fig.add_subplot(gs[1, :])
    total_genes = len(best_ind["weights"])
    x_dices = np.arange(dice_size)
    x_actions = np.arange(dice_size, total_genes)

    # Barres pour le meilleur individu
    ax_best.bar(x_dices, w_dices_best, color="#0d9488", edgecolor="black", alpha=0.85, label="Meilleur — Poids Dés (15)")
    ax_best.bar(x_actions, w_action_best, color="#4f46e5", edgecolor="black", alpha=0.85, label="Meilleur — Poids Actions (39)")

    # Superposition de la moyenne de la population pour repérer les gènes atypiques du champion
    ax_best.plot(
        np.arange(total_genes),
        mean_weights,
        color="#ef4444",
        marker="_",
        markersize=8,
        linestyle="None",
        markeredgewidth=2,
        label="Moyenne de la population",
    )

    ax_best.axhline(0, color="black", linewidth=0.9)
    ax_best.axvline(dice_size - 0.5, color="black", linestyle="--", linewidth=1.5)
    ax_best.set_ylim(-1.15, 1.15)
    ax_best.set_xticks(np.arange(0, total_genes, 2))
    ax_best.set_title(f"Profil génétique du Meilleur Individu (Rang 1 — Fitness : {best_fit})", fontweight="bold")
    ax_best.set_xlabel("Index du poids dans le génome")
    ax_best.set_ylabel("Valeur du poids")
    ax_best.legend(loc="lower right", ncol=3)

    if save_path:
        plt.savefig(save_path, dpi=150)
    if show:
        plt.show()
    else:
        plt.close(fig)


# Exemple d'utilisation :
if __name__ == "__main__":
    plot_ga_generation("checkpoints_population/population_gen_100.json", save_path="checkpoints_population/gen_050_report.png")