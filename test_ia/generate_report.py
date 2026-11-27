import json
import math
import statistics
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog


def select_json_file() -> Path | None:
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    root = tk.Tk()
    root.withdraw()
    file_path = filedialog.askopenfilename(
        title="Sélectionner un fichier JSON de génération",
        filetypes=[("Fichiers JSON", "*.json"), ("Tous les fichiers", "*.*")]
    )
    return Path(file_path) if file_path else None


def interpret_weight(val: float) -> str:
    if val >= 0.75:
        return "Très fort (+)"
    if val >= 0.25:
        return "Modéré (+)"
    if val > -0.25:
        return "Neutre (~0)"
    if val > -0.75:
        return "Modéré (-)"
    return "Très fort (-)"


def format_weight_table(weights: list[float], schema_list: list[dict], prefix: str) -> str:
    lines = [
        "| Index | Attribut | Poids | Intensité | Signification (-1) | Signification (+1) |",
        "| :---: | :--- | :---: | :--- | :--- | :--- |"
    ]
    schema_map = {item["index"]: item for item in schema_list}

    for idx, w in enumerate(weights):
        meta = schema_map.get(idx, {})
        name = meta.get("name", f"{prefix}_{idx}")
        desc = meta.get("description", "")
        label = f"**{name}**<br>_{desc}_" if desc else f"**{name}**"
        neg_1 = meta.get("neg_1", "Inhibition / évitement")
        pos_1 = meta.get("pos_1", "Activation / priorité")
        lines.append(
            f"| {idx} | {label} | `{w:+.4f}` | {interpret_weight(w)} | {neg_1} | {pos_1} |"
        )
    return "\n".join(lines)


def compute_diversity(individuals: list[dict]) -> float:
    """Calcule l'écart-type moyen par gène sur l'ensemble de la population."""
    if len(individuals) < 2:
        return 0.0
    all_weights = [ind["weights"] for ind in individuals]
    num_genes = len(all_weights[0])
    stds = [
        statistics.stdev(ind_w[g] for ind_w in all_weights)
        for g in range(num_genes)
    ]
    return statistics.mean(stds)


def generate_markdown_report(data: dict, source_name: str) -> str:
    gen = data.get("generation", "?")
    pop_size = data.get("population_size", len(data.get("individuals", [])))
    individuals = sorted(data.get("individuals", []), key=lambda x: x.get("rank", 999))
    best = individuals[0]
    schema = data.get("schema", {})

    fitnesses = [ind["fitness"] for ind in individuals]
    best_fit = data.get("best_fitness", max(fitnesses))
    mean_fit = data.get("mean_fitness", statistics.mean(fitnesses))
    median_fit = statistics.median(fitnesses)
    std_fit = statistics.stdev(fitnesses) if len(fitnesses) > 1 else 0.0
    worst_fit = min(fitnesses)

    # Comptage des clones du meilleur score (convergence)
    top_clones = sum(1 for f in fitnesses if math.isclose(f, best_fit, rel_tol=1e-5))
    genetic_diversity = compute_diversity(individuals)

    # Top 5 gènes les plus influents (en valeur absolue) chez le meilleur individu
    w_dices = best.get("weights_dices", [])
    w_action = best.get("weights_action", [])
    dices_schema = {m["index"]: m.get("name", f"dice_{m['index']}") for m in schema.get("weights_dices", [])}
    action_schema = {m["index"]: m.get("name", f"action_{m['index']}") for m in schema.get("weights_action", [])}

    ranked_genes = []
    for i, val in enumerate(w_dices):
        ranked_genes.append((abs(val), val, f"[Dés] {dices_schema.get(i, f'dice_{i}')}"))
    for i, val in enumerate(w_action):
        ranked_genes.append((abs(val), val, f"[Action] {action_schema.get(i, f'action_{i}')}"))
    ranked_genes.sort(reverse=True, key=lambda x: x[0])

    top_genes_md = "\n".join(
        f"- **{name}** : `{val:+.4f}` ({interpret_weight(val)})"
        for _, val, name in ranked_genes[:8]
    )

    # Analyse de convergence par gène sur la population (gènes quasi figés)
    all_w = [ind["weights"] for ind in individuals]
    frozen_genes = []
    for g_idx in range(len(all_w[0])):
        g_vals = [w[g_idx] for w in all_w]
        g_std = statistics.stdev(g_vals) if len(g_vals) > 1 else 0.0
        if g_std < 0.02:
            if g_idx < len(w_dices):
                g_name = f"[Dés] {dices_schema.get(g_idx, f'dice_{g_idx}')}"
            else:
                a_idx = g_idx - len(w_dices)
                g_name = f"[Action] {action_schema.get(a_idx, f'action_{a_idx}')}"
            frozen_genes.append(f"- **{g_name}** : moyenne `{statistics.mean(g_vals):+.4f}` (écart-type `{g_std:.4f}`)")

    frozen_section = "\n".join(frozen_genes) if frozen_genes else "_Aucun gène n'est totalement figé (écart-type < 0.02)._"

    report = f"""# Rapport d'évolution — Génération {gen}
**Fichier source :** `{source_name}`  
**Taille de la population :** {pop_size} individus | **Taille vecteur S :** {len(w_dices)} (dés) + {len(w_action)} (actions)

---

## 1. Analyse Globale de la Population

| Indicateur | Valeur | Interprétation |
| :--- | :---: | :--- |
| **Meilleure Fitness** | `{best_fit:.2f}` | Score maximal atteint sur cette génération |
| **Fitness Moyenne** | `{mean_fit:.2f}` | Performance globale de la population |
| **Fitness Médiane** | `{median_fit:.2f}` | Sépare les 50 % meilleurs des 50 % moins bons |
| **Écart-type Fitness** | `{std_fit:.2f}` | Dispersion des performances |
| **Fitness Minimale** | `{worst_fit:.2f}` | Score le plus faible |
| **Individus au score max** | `{top_clones} / {pop_size}` | Nombre d'individus partageant la fitness maximale |
| **Diversité génétique** | `{genetic_diversity:.4f}` | Écart-type moyen des poids (0 = population identique) |

### Gènes convergents (quasi-identiques dans toute la population)
Ces attributs ont été fortement sélectionnés et varient très peu d'un individu à l'autre :
{frozen_section}

---

## 2. Profil du Meilleur Individu (Rang #1)

- **Fitness :** `{best['fitness']:.4f}`
- **Nombre total de poids :** {len(best.get('weights', []))}

### Top 8 des facteurs les plus décisifs (valeur absolue)
{top_genes_md}

### Détail complet — Allocation des Dés (`weights_dices`)
{format_weight_table(w_dices, schema.get("weights_dices", []), "dice")}

### Détail complet — Choix des Actions (`weights_action`)
{format_weight_table(w_action, schema.get("weights_action", []), "action")}
"""
    return report


def main():
    json_path = select_json_file()
    if not json_path or not json_path.exists():
        print("Aucun fichier valide sélectionné.")
        return

    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    report_content = generate_markdown_report(data, json_path.name)
    output_path = json_path.with_name(f"rapport_{json_path.stem}.md")

    with output_path.open("w", encoding="utf-8") as f:
        f.write(report_content)

    print(f"Rapport généré avec succès : {output_path}")


if __name__ == "__main__":
    main()