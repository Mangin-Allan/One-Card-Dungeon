"""
Suivi de l'évolution de la stratégie de l'IA au fil des générations d'une simulation.

Là où `generate_report.py` décrit UNE génération, ce script compare tous les checkpoints
(population_gen_XXX.json, toutes les 25 générations) d'une simulation et produit :
- des courbes (fitness, poids du « build », poids du style de combat) ;
- des parties rejouées avec le meilleur génome de chaque checkpoint, pour mesurer ce que l'IA
  fait vraiment (récompenses choisies, étage atteint, victoires) ;
- un rapport en français qui nomme la stratégie (ex. « Tank sniper ») et son évolution.

Deux sources, à ne pas confondre dans les conclusions :
- les POIDS du génome : disponibles pour toutes les simulations, mais un poids seul ne dit pas
  ce que l'IA choisit (le score est linéaire et compare des plateaux entre eux) ;
- les PARTIES REJOUÉES : ce que l'IA fait réellement. Possible seulement si le génome a la taille
  attendue par le code actuel (génome à 3 cerveaux : simulations 007 et suivantes).
Les poids des dés (S_dices) ne sont pas analysés : avec PLANIFIER_DES = True ils ne servent pas.

Usage (depuis n'importe où, avec le venv) :
    python test_ia/evolution_strategie.py                       # dernière simulation
    python test_ia/evolution_strategie.py simulations/simulation_005
    python test_ia/evolution_strategie.py --parties 50          # plus de parties rejouées
    python test_ia/evolution_strategie.py --sans-rejeu          # poids seulement (rapide)
"""

import argparse
import json
import os
import re
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # pas de fenêtre : les graphiques sont écrits en PNG
import matplotlib.pyplot as plt
import numpy as np

RACINE = Path(__file__).resolve().parents[1]
DOSSIER_SIMULATIONS = RACINE / "simulations"
FICHIER_SEEDS = DOSSIER_SIMULATIONS / "seeds_duel_005_006.json"
TOP_N = 10  # individus utilisés pour la moyenne « population »

RECOMPENSES = ["soin", "move", "attaque", "defense", "portee"]
COULEURS_RECOMPENSES = {
    "soin": "#e45756",
    "move": "#54a24b",
    "attaque": "#f58518",
    "defense": "#4c78a8",
    "portee": "#b279a2",
}
NOMS_RECOMPENSES = {
    "soin": "Soin (PV au max)",
    "move": "+1 Move",
    "attaque": "+1 Attaque",
    "defense": "+1 Défense",
    "portee": "+1 Portée",
}

# Poids du « build » : ce que l'IA veut améliorer en fin d'étage (vecteur S_action).
POIDS_BUILD = {
    "base_move": "Move",
    "base_attack": "Attaque",
    "base_defense": "Défense",
    "base_range": "Portée",
}

# Indicateurs de style de combat : moyenne de plusieurs poids S_action, avec un signe qui rend
# la lecture directe (positif = l'IA recherche ce comportement). Les noms des deux versions du
# vecteur sont listés : un nom absent du schéma est ignoré (m{i}_ = un emplacement par monstre).
INDICATEURS_STYLE = {
    "Kiting (tirer sans être touché)": [("m{i}_kiting_advantage", +1), ("has_kiting_advantage", +1), ("safe_kite", +1)],
    "Garde ses distances": [("m{i}_path_dist", +1), ("min_monster_path_dist", +1), ("mean_monster_dist", +1), ("threat_margin", +1)],
    "Se met à couvert": [("real_incoming_damage", -1), ("is_completely_safe", +1), ("can_be_hit_count", -1)],
    "Fuit les monstres qui arrivent": [("threat_next_turn", -1), ("threat_damage", -1), ("lethal_threat", -1), ("escape_tiles", +1)],
    "Veut vider la salle vite": [
        ("monsters_hp_left", -1), ("m{i}_hits_left", -1), ("sum_monsters_hp_ratio", -1), ("alive_monsters_ratio", -1),
        ("hit_next_turn", +1), ("kills_next_turn", +1),
    ],
}


# --------------------------------------------------------------------------------------------
# Lecture des fichiers
# --------------------------------------------------------------------------------------------

def lire_json(chemin: Path) -> object:
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def derniere_simulation() -> Path:
    dossiers = [d for d in DOSSIER_SIMULATIONS.glob("simulation_*") if d.is_dir()]
    if not dossiers:
        raise SystemExit(f"Aucun dossier simulation_* dans {DOSSIER_SIMULATIONS}")
    return max(dossiers, key=lambda d: int(re.sub(r"\D", "", d.name) or 0))


def charger_checkpoints(dossier: Path) -> list[dict]:
    fichiers = sorted((dossier / "checkpoints_population").glob("population_gen_*.json"))
    checkpoints = [lire_json(f) for f in fichiers]
    return sorted(checkpoints, key=lambda c: c["generation"])


def poids_par_nom(checkpoint: dict, individu: dict, cerveau: str = "weights_action") -> dict[str, float]:
    """Poids d'un cerveau d'un individu, indexés par nom (le schéma change d'une simulation à l'autre)."""
    schema = checkpoint["schema"].get(cerveau)
    w = individu.get(cerveau)
    if schema is None or w is None:
        return {}
    return {f["name"]: w[f["index"]] for f in schema if f["index"] < len(w)}


def poids_build(checkpoint: dict, individu: dict) -> dict[str, float]:
    """Poids qui choisissent la récompense : cerveau dédié s'il existe, sinon le vecteur d'action."""
    return poids_par_nom(checkpoint, individu, "weights_reward") or poids_par_nom(checkpoint, individu)


def valeur_indicateur(poids: dict[str, float], termes: list[tuple[str, int]]) -> float | None:
    valeurs = []
    for nom, signe in termes:
        noms = [nom.format(i=i) for i in range(1, 5)] if "{i}" in nom else [nom]
        valeurs += [signe * poids[n] for n in noms if n in poids]
    return float(np.mean(valeurs)) if valeurs else None


def analyser_poids(checkpoint: dict) -> dict:
    """Poids du meilleur individu et moyenne ± écart-type du top N, pour le build et le style."""
    individus = sorted(checkpoint["individuals"], key=lambda ind: ind["rank"])

    def stats(fonction, lire=poids_par_nom) -> dict[str, float | None]:
        meilleur = lire(checkpoint, individus[0])
        top = [lire(checkpoint, ind) for ind in individus[:TOP_N]]
        valeurs = [v for v in (fonction(p) for p in top) if v is not None]
        return {
            "meilleur": fonction(meilleur),
            "moyenne": float(np.mean(valeurs)) if valeurs else None,
            "ecart": float(np.std(valeurs)) if valeurs else None,
        }

    return {
        "generation": checkpoint["generation"],
        "best_fitness": checkpoint["best_fitness"],
        "mean_fitness": checkpoint["mean_fitness"],
        "build": {nom: stats(lambda p, n=nom: p.get(n), poids_build) for nom in POIDS_BUILD},
        "style": {nom: stats(lambda p, t=t: valeur_indicateur(p, t)) for nom, t in INDICATEURS_STYLE.items()},
    }


# --------------------------------------------------------------------------------------------
# Parties rejouées
# --------------------------------------------------------------------------------------------

_espions_installes = False
_journal: dict = {}


def _installer_espions() -> None:
    """
    Enregistre ce qui se passe dans `jouer_une_partie` sans modifier genetic_trainer.py :
    - la récompense choisie à chaque fin d'étage (seul appel de choisir_meilleure_action en jeu réel) ;
    - les statistiques de fin de partie (arguments passés à compute_fitness).
    """
    global _espions_installes
    if _espions_installes:
        return
    sys.path.insert(0, str(RACINE / "test_ia"))
    os.chdir(RACINE)  # MAP_PATH de genetic_trainer est relatif à la racine du dépôt
    import genetic_trainer as gt
    from ocd_lib.actions.RewardHpAction import RewardHpAction
    from ocd_lib.actions.RewardStatAction import RewardStatAction

    choisir_original = gt.choisir_meilleure_action
    fitness_originale = gt.compute_fitness

    def choisir_espion(gm, actions, *args, **kwargs):
        action, score = choisir_original(gm, actions, *args, **kwargs)
        if isinstance(action, RewardHpAction):
            _journal["recompenses"].append("soin")
        elif isinstance(action, RewardStatAction):
            for stat, nom in (("move", "move"), ("attack", "attaque"), ("defense", "defense"), ("range", "portee")):
                if getattr(action, stat, 0):
                    _journal["recompenses"].append(nom)
        return action, score

    def fitness_espion(**kwargs):
        _journal["stats"] = kwargs
        return fitness_originale(**kwargs)

    gt.choisir_meilleure_action = choisir_espion
    gt.compute_fitness = fitness_espion
    _espions_installes = True


def taille_genome_attendue() -> int:
    _installer_espions()
    import convertor
    return convertor.GENOME_SIZE


def features_differentes(features: dict | None) -> list[str]:
    _installer_espions()
    import convertor
    return convertor.features_differentes(features)


def rejouer_partie(args: tuple[int, list[float], int]) -> dict:
    """Tâche d'un worker : joue une partie et renvoie ce que l'IA a fait."""
    num_checkpoint, genome, seed = args
    _installer_espions()
    import genetic_trainer as gt

    _journal.clear()
    _journal["recompenses"] = []
    fitness = gt.jouer_une_partie(np.array(genome, dtype=np.float32), seed)
    stats = _journal.get("stats", {})
    return {
        "checkpoint": num_checkpoint,
        "seed": seed,
        "fitness": fitness,
        "gagne": bool(stats.get("won", False)),
        "etages": stats.get("levels_cleared", 0),
        "degats_subis": stats.get("total_damage_taken", 0),
        "tours": stats.get("turns_played", 0),
        "recompenses": list(_journal["recompenses"]),
    }


def rejouer_checkpoints(checkpoints: list[dict], seeds: list[int]) -> list[list[dict]]:
    taches = [
        (i, min(c["individuals"], key=lambda ind: ind["rank"])["weights"], seed)
        for i, c in enumerate(checkpoints)
        for seed in seeds
    ]
    resultats: list[list[dict]] = [[] for _ in checkpoints]
    nb_workers = max(1, (os.cpu_count() or 2) - 1)
    debut = time.time()
    print(f"Rejeu de {len(taches)} parties sur {nb_workers} processus...")
    with ProcessPoolExecutor(max_workers=nb_workers) as executor:
        for n, r in enumerate(executor.map(rejouer_partie, taches, chunksize=1), start=1):
            resultats[r["checkpoint"]].append(r)
            if n % 20 == 0 or n == len(taches):
                print(f"  {n}/{len(taches)} parties ({time.time() - debut:.0f} s)")
    return resultats


def resumer_parties(parties: list[dict]) -> dict:
    nb = len(parties)
    compte = Counter(r for p in parties for r in p["recompenses"])
    par_etage: list[Counter] = []
    for p in parties:
        for etage, r in enumerate(p["recompenses"]):
            while len(par_etage) <= etage:
                par_etage.append(Counter())
            par_etage[etage][r] += 1
    return {
        "nb_parties": nb,
        "victoires": sum(p["gagne"] for p in parties) / nb,
        "etages_moyen": statistics.mean(p["etages"] for p in parties),
        "degats_moyen": statistics.mean(p["degats_subis"] for p in parties),
        "tours_moyen": statistics.mean(p["tours"] for p in parties),
        "fitness_moyenne": statistics.mean(p["fitness"] for p in parties),
        "fitness_ecart": statistics.pstdev(p["fitness"] for p in parties),
        "recompenses_par_partie": {r: compte[r] / nb for r in RECOMPENSES},
        "par_etage": [{r: c[r] for r in RECOMPENSES} for c in par_etage],
    }


# --------------------------------------------------------------------------------------------
# Interprétation
# --------------------------------------------------------------------------------------------

def nommer_build(recompenses: dict[str, float]) -> tuple[str, str]:
    """
    Nom d'archétype à partir des récompenses réellement choisies (moyenne par partie).
    Les parts sont calculées sur les améliorations de stats seulement ; le soin est traité à part.
    """
    stats = {r: recompenses[r] for r in ("move", "attaque", "defense", "portee")}
    total_stats = sum(stats.values())
    total = total_stats + recompenses["soin"]
    if total == 0:
        return "Indéterminé", "aucune récompense prise (l'IA meurt avant la fin du premier étage)."
    part = {r: v / total_stats for r, v in stats.items()} if total_stats else dict.fromkeys(stats, 0.0)
    part_soin = recompenses["soin"] / total

    if part["defense"] >= 0.5 and part["portee"] >= 0.2:
        nom, idee = "Tank sniper", "encaisse grâce à la défense et frappe de loin grâce à la portée"
    elif part["defense"] >= 0.5 and part["attaque"] >= 0.25:
        nom, idee = "Tank bagarreur", "monte surtout la défense, avec assez d'attaque pour finir les salles"
    elif part["defense"] >= 0.5:
        nom, idee = "Tank", "mise presque tout sur la défense pour encaisser les coups"
    elif part["portee"] >= 0.4 or (part["attaque"] >= 0.4 and part["portee"] >= 0.2):
        nom, idee = "Sniper", "cherche à frapper fort et de loin"
    elif part["attaque"] >= 0.5:
        nom = "Berserker" if part["defense"] < 0.15 else "Combattant"
        idee = "mise sur l'attaque pour tuer vite"
    elif part["move"] >= 0.3:
        nom, idee = "Éclaireur", "privilégie la mobilité pour se placer"
    else:
        nom, idee = "Équilibré", "répartit ses améliorations sans stat dominante"

    if part_soin >= 0.3:
        nom += " régénérant"
        idee += f", et prend souvent le soin ({part_soin:.0%} des récompenses)"
    return nom, idee + "."


def decrire_style(style: dict[str, dict]) -> list[str]:
    """Phrases sur le style de combat, d'après la moyenne du top N (poids, donc tendance seulement)."""
    phrases = []
    for nom, s in style.items():
        v = s["moyenne"]
        if v is None:
            continue
        if v >= 0.25:
            phrases.append(f"**{nom}** : oui (indicateur {v:+.2f})")
        elif v <= -0.25:
            phrases.append(f"**{nom}** : non, plutôt l'inverse (indicateur {v:+.2f})")
    return phrases or ["Aucun trait de style ne se dégage nettement (tous les indicateurs entre -0.25 et +0.25)."]


def ordre_build_poids(build: dict[str, dict]) -> str:
    """Classement des stats d'après les poids du top N (préférence relative, pas absolue)."""
    tri = sorted(
        ((POIDS_BUILD[n], s["moyenne"]) for n, s in build.items() if s["moyenne"] is not None),
        key=lambda x: -x[1],
    )
    return " > ".join(f"{nom} ({v:+.2f})" for nom, v in tri)


# --------------------------------------------------------------------------------------------
# Graphiques
# --------------------------------------------------------------------------------------------

def _style_axes(ax, titre: str, xlabel: str, ylabel: str) -> None:
    ax.set_title(titre, fontsize=12, loc="left")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)


def graphe_fitness(historique: list[dict], generations_cp: list[int], sortie: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 4.5))
    g = [h["generation"] for h in historique]
    ax.plot(g, [h["max_fitness"] for h in historique], color="#4c78a8", alpha=0.5, label="Meilleur de la génération")
    ax.plot(g, [h["mean_fitness"] for h in historique], color="#54a24b", label="Moyenne de la population")
    ax.plot(g, [h["record_fitness"] for h in historique], color="#e45756", linewidth=2, label="Record")
    for gen in generations_cp:
        ax.axvline(gen, color="grey", linestyle=":", linewidth=1)
    _style_axes(ax, "Fitness au fil des générations (pointillés : checkpoints)", "Génération", "Fitness")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(sortie, dpi=120)
    plt.close(fig)


SEUIL_STYLE = 0.25  # en dessous (en valeur absolue), un indicateur de style est considéré neutre


def graphe_style(analyses: list[dict], sortie: Path) -> None:
    """
    Un petit graphe par indicateur de style : moyenne du top N avec barre d'écart-type, meilleur
    individu en croix, et zone neutre grisée. Un point hors de la zone grise ET dont la barre ne
    la traverse pas est un trait de style net.
    """
    noms = list(INDICATEURS_STYLE)
    gens = [a["generation"] for a in analyses]
    x = np.arange(len(gens))
    fig, axes = plt.subplots(1, len(noms), figsize=(3.1 * len(noms), 3.8), sharey=True)
    for ax, nom in zip(np.atleast_1d(axes), noms):
        moy = np.array([a["style"][nom]["moyenne"] for a in analyses], dtype=float)
        ec = np.array([a["style"][nom]["ecart"] for a in analyses], dtype=float)
        best = np.array([a["style"][nom]["meilleur"] for a in analyses], dtype=float)
        net = (np.abs(moy) >= SEUIL_STYLE) & (np.abs(moy) - ec > 0)
        couleurs = ["#4c78a8" if m > 0 else "#e45756" for m in moy]

        ax.axhspan(-SEUIL_STYLE, SEUIL_STYLE, color="grey", alpha=0.12, linewidth=0)
        ax.axhline(0, color="black", linewidth=0.7)
        ax.errorbar(x, moy, yerr=ec, fmt="none", ecolor="grey", elinewidth=1.2, capsize=3)
        for xi, m, c, n in zip(x, moy, couleurs, net):
            ax.scatter(xi, m, s=70, color=c if n else "white", edgecolors=c, linewidths=2, zorder=3)
        ax.scatter(x, best, marker="x", color="black", s=25, alpha=0.6, zorder=3)

        ax.set_title(nom.replace(" (", "\n("), fontsize=10)
        ax.set_xticks(x, [str(g) for g in gens])
        ax.set_xlabel("Génération")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.25)
        ax.set_ylim(-1, 1)
    np.atleast_1d(axes)[0].set_ylabel("Indicateur (+ = recherché)")
    fig.suptitle("Style de combat au fil des générations", x=0.01, ha="left", fontsize=12)
    fig.text(0.01, 0.01,
             f"Point plein : trait net (hors zone grise, top {TOP_N} d'accord). Point vide : pas de tendance nette. "
             "Barre : écart-type du top 10. Croix : meilleur individu. Bleu = recherché, rouge = évité.",
             fontsize=8, color="grey")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(sortie, dpi=120)
    plt.close(fig)


def graphe_indicateurs(analyses: list[dict], cle: str, noms: dict[str, str], titre: str, sortie: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 4.8))
    gens = [a["generation"] for a in analyses]
    couleurs = plt.get_cmap("tab10")
    for i, (nom, label) in enumerate(noms.items()):
        moy = np.array([a[cle][nom]["moyenne"] for a in analyses], dtype=float)
        ec = np.array([a[cle][nom]["ecart"] for a in analyses], dtype=float)
        best = np.array([a[cle][nom]["meilleur"] for a in analyses], dtype=float)
        c = couleurs(i)
        ax.plot(gens, moy, marker="o", color=c, linewidth=2, label=label)
        ax.fill_between(gens, moy - ec, moy + ec, color=c, alpha=0.12)
        ax.plot(gens, best, marker="x", linestyle="--", color=c, alpha=0.6)
    ax.axhline(0, color="black", linewidth=0.8)
    _style_axes(ax, titre, "Génération", "Poids")
    ax.set_xticks(gens)
    ax.legend(frameon=False, fontsize=9, loc="center left", bbox_to_anchor=(1, 0.5))
    ax.text(0.0, -0.2, f"Trait plein : moyenne du top {TOP_N} (bande = écart-type). Pointillés : meilleur individu.",
            transform=ax.transAxes, fontsize=8, color="grey")
    fig.tight_layout()
    fig.savefig(sortie, dpi=120)
    plt.close(fig)


def graphe_recompenses(analyses: list[dict], resumes: list[dict], noms_build: list[str], sortie: Path) -> None:
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(12, 4.8), gridspec_kw={"width_ratios": [3, 2]})
    etiquettes = [f"Gén. {a['generation']}" for a in analyses]
    bas = np.zeros(len(resumes))
    for r in RECOMPENSES:
        v = np.array([s["recompenses_par_partie"][r] for s in resumes])
        ax.bar(etiquettes, v, bottom=bas, color=COULEURS_RECOMPENSES[r], label=NOMS_RECOMPENSES[r])
        bas += v
    for x, (hauteur, nom) in enumerate(zip(bas, noms_build)):
        ax.text(x, hauteur + 0.1, nom, ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax.set_ylim(0, max(bas) * 1.18 + 0.5)
    _style_axes(ax, "Récompenses choisies (moyenne par partie rejouée)", "", "Récompenses par partie")
    ax.legend(frameon=False, fontsize=8, loc="upper left")

    ax2.plot(etiquettes, [s["victoires"] * 100 for s in resumes], marker="o", color="#e45756", label="Victoires (%)")
    ax2.set_ylim(0, 105)
    _style_axes(ax2, "Résultats des parties rejouées", "", "Victoires (%)")
    ax3 = ax2.twinx()
    ax3.plot(etiquettes, [s["etages_moyen"] for s in resumes], marker="s", color="#4c78a8", label="Étages franchis")
    ax3.set_ylabel("Étages franchis (moyenne)")
    ax3.spines[["top"]].set_visible(False)
    lignes = ax2.get_lines() + ax3.get_lines()
    ax2.legend(lignes, [ligne.get_label() for ligne in lignes], frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(sortie, dpi=120)
    plt.close(fig)


def graphe_par_etage(resume: dict, generation: int, sortie: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 4.5))
    etages = [f"Fin {i + 1}" for i in range(len(resume["par_etage"]))]
    bas = np.zeros(len(etages))
    for r in RECOMPENSES:
        v = np.array([e[r] for e in resume["par_etage"]], dtype=float)
        ax.bar(etages, v, bottom=bas, color=COULEURS_RECOMPENSES[r], label=NOMS_RECOMPENSES[r])
        bas += v
    _style_axes(ax, f"Génération {generation} : récompense choisie à chaque fin d'étage",
                "Étage terminé", "Nombre de parties")
    ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1, 0.5))
    fig.tight_layout()
    fig.savefig(sortie, dpi=120)
    plt.close(fig)


# --------------------------------------------------------------------------------------------
# Rapport
# --------------------------------------------------------------------------------------------

def ecrire_rapport(
    dossier: Path,
    dossier_sortie: Path,
    analyses: list[dict],
    resumes: list[dict] | None,
    raison_sans_rejeu: str | None,
) -> Path:
    L: list[str] = []
    gens = [a["generation"] for a in analyses]
    L.append(f"# Évolution de la stratégie de l'IA — {dossier.name}\n")
    L.append(f"**Checkpoints analysés :** générations {', '.join(map(str, gens))}  ")
    if resumes:
        L.append(f"**Parties rejouées :** {resumes[0]['nb_parties']} par checkpoint, sur les mêmes seeds  ")
    L.append("**Généré par :** `test_ia/evolution_strategie.py`\n")
    L.append("> **Comment lire ce rapport.** Les conclusions marquées *(parties)* viennent de parties "
             "réellement rejouées avec le meilleur génome : c'est ce que l'IA fait. Celles marquées "
             "*(poids)* viennent des poids du génome : elles indiquent une tendance, pas un comportement "
             "garanti, car un poids n'a de sens que comparé aux autres.\n")
    if len(analyses) < 3:
        L.append(f"> ⚠️ Seulement {len(analyses)} checkpoint(s) : les courbes ont très peu de points.\n")

    # --- Synthèse
    L.append("## 1. En bref\n")
    if resumes:
        noms = [nommer_build(s["recompenses_par_partie"]) for s in resumes]
        premier, dernier = resumes[0], resumes[-1]
        L.append(f"- **Stratégie finale (gén. {gens[-1]}) :** **{noms[-1][0]}**, l'IA {noms[-1][1]} *(parties)*")
        trajet = " → ".join(dict.fromkeys(n for n, _ in noms))
        if len({n for n, _ in noms}) > 1:
            L.append(f"- **La stratégie a changé en cours de route :** {trajet} *(parties)*")
        else:
            L.append(f"- **La stratégie est restée la même** sur tous les checkpoints ({trajet}) *(parties)*")
        L.append(f"- **Victoires :** {premier['victoires']:.0%} à la gén. {gens[0]} → "
                 f"{dernier['victoires']:.0%} à la gén. {gens[-1]} *(parties)*")
        L.append(f"- **Étages franchis en moyenne :** {premier['etages_moyen']:.1f} → {dernier['etages_moyen']:.1f} *(parties)*")
    else:
        L.append(f"- Parties non rejouées : {raison_sans_rejeu} Le nom de stratégie n'est donc pas calculé.")
    L.append(f"- **Préférence de build à la gén. {gens[-1]} :** {ordre_build_poids(analyses[-1]['build'])} *(poids)*\n")

    # --- Fitness
    L.append("## 2. Progression de l'entraînement\n")
    L.append("![Fitness](fitness.png)\n")
    L.append("| Génération | Meilleure fitness | Fitness moyenne |")
    L.append("| :---: | :---: | :---: |")
    for a in analyses:
        L.append(f"| {a['generation']} | {a['best_fitness']:.0f} | {a['mean_fitness']:.0f} |")
    L.append("\nLa meilleure fitness d'une génération est le meilleur de plusieurs scores bruités : elle "
             "surestime le vrai niveau. Les parties rejouées (§ 3) donnent une mesure plus fiable.\n")

    # --- Parties rejouées
    L.append("## 3. Ce que l'IA fait vraiment *(parties)*\n")
    if resumes:
        L.append("![Récompenses](recompenses.png)\n")
        L.append("| Génération | Stratégie | Soin | Move | Attaque | Défense | Portée | Victoires | Étages | Dégâts subis | Fitness |")
        L.append("| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
        for a, s, (nom, _) in zip(analyses, resumes, noms):
            r = s["recompenses_par_partie"]
            L.append(f"| {a['generation']} | {nom} | {r['soin']:.1f} | {r['move']:.1f} | {r['attaque']:.1f} | "
                     f"{r['defense']:.1f} | {r['portee']:.1f} | {s['victoires']:.0%} | {s['etages_moyen']:.1f} | "
                     f"{s['degats_moyen']:.1f} | {s['fitness_moyenne']:.0f} ± {s['fitness_ecart']:.0f} |")
        L.append("\nLes récompenses sont des moyennes par partie : une partie perdue tôt en prend moins.\n")
        L.append(f"### Quelle récompense à quel moment (génération {gens[-1]})\n")
        L.append("![Récompenses par étage](recompenses_par_etage.png)\n")
        for i, e in enumerate(resumes[-1]["par_etage"]):
            total = sum(e.values())
            if total:
                top = max(e, key=e.get)
                L.append(f"- Fin de l'étage {i + 1} : **{NOMS_RECOMPENSES[top]}** dans {e[top] / total:.0%} "
                         f"des cas ({total} parties arrivées là)")
        L.append("")
    else:
        L.append(f"Non disponible : {raison_sans_rejeu}\n")

    # --- Poids
    L.append("## 4. Ce que le génome privilégie *(poids)*\n")
    L.append("### Build : quelle stat améliorer en fin d'étage\n")
    L.append("![Poids du build](poids_build.png)\n")
    L.append("Seul l'**ordre** entre ces quatre poids compte : en fin d'étage, l'IA compare les plateaux "
             "obtenus avec chaque récompense, et la stat au poids le plus haut l'emporte (à autres "
             "features égales).\n")
    for a in analyses:
        L.append(f"- Gén. {a['generation']} : {ordre_build_poids(a['build'])}")
    L.append("\n### Style de combat\n")
    L.append("![Poids du style](poids_style.png)\n")
    L.append("Chaque indicateur regroupe plusieurs poids, avec un signe choisi pour que **positif = l'IA "
             "recherche ce comportement**. Seuls les points pleins sont des traits nets : hors de la "
             f"zone neutre, et les {TOP_N} meilleurs sont d'accord sur le signe.\n")
    for a in analyses:
        L.append(f"**Génération {a['generation']}**\n")
        L += [f"- {p}" for p in decrire_style(a["style"])]
        L.append("")

    L.append("## 5. Limites\n")
    L.append(f"- Les poids « population » sont ceux des {TOP_N} meilleurs du checkpoint, pas de toute la population.")
    L.append("- Les poids des dés ne sont pas analysés : avec `PLANIFIER_DES = True`, ils ne servent pas.")
    if resumes:
        L.append(f"- {resumes[0]['nb_parties']} parties par checkpoint : un écart de quelques points de "
                 "pourcentage de victoires n'est pas significatif.")
    L.append("- Les seuils qui donnent les noms de stratégie (ex. défense ≥ 50 % des améliorations) sont "
             "des choix de lecture, définis dans `nommer_build`.")

    chemin = dossier_sortie / "rapport_evolution_strategie.md"
    chemin.write_text("\n".join(L) + "\n", encoding="utf-8")
    return chemin


# --------------------------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("simulation", nargs="?", help="Dossier de la simulation (défaut : la dernière)")
    parser.add_argument("--parties", type=int, default=30, help="Parties rejouées par checkpoint (défaut : 30)")
    parser.add_argument("--sans-rejeu", action="store_true", help="N'analyse que les poids (rapide)")
    args = parser.parse_args()

    dossier = Path(args.simulation).resolve() if args.simulation else derniere_simulation()
    checkpoints = charger_checkpoints(dossier)
    if not checkpoints:
        raise SystemExit(f"Aucun checkpoint dans {dossier / 'checkpoints_population'}")
    print(f"Simulation : {dossier.name} | checkpoints : {[c['generation'] for c in checkpoints]}")

    dossier_sortie = dossier / "evolution_strategie"
    dossier_sortie.mkdir(exist_ok=True)

    # Classe et features : celles des checkpoints, sinon celles du génome record de la simulation
    meta = lire_json(dossier / "best_genome.json") if (dossier / "best_genome.json").exists() else {}
    classe = checkpoints[-1].get("classe") or meta.get("classe")
    if classe:
        os.environ["OCD_CLASSE"] = classe  # lu par les workers du rejeu
        print(f"Classe : {classe}")
    features = checkpoints[-1].get("features") or meta.get("features")

    analyses = [analyser_poids(c) for c in checkpoints]
    historique_path = dossier / "training_history.json"
    historique = lire_json(historique_path) if historique_path.exists() else checkpoints[-1]["history"]

    graphe_fitness(historique, [a["generation"] for a in analyses], dossier_sortie / "fitness.png")
    graphe_indicateurs(analyses, "build", POIDS_BUILD, "Poids du build : stat à améliorer en fin d'étage",
                       dossier_sortie / "poids_build.png")
    graphe_style(analyses, dossier_sortie / "poids_style.png")

    resumes = None
    raison = None
    if args.sans_rejeu:
        raison = "option `--sans-rejeu`."
    else:
        taille = len(checkpoints[0]["individuals"][0]["weights"])
        attendue = taille_genome_attendue()
        differentes = features_differentes(features)
        if taille != attendue:
            raison = (f"le génome de cette simulation a {taille} poids alors que le code actuel en attend "
                      f"{attendue} (simulation faite avec une ancienne version des features).")
        elif differentes:
            raison = (f"les features de cette simulation diffèrent du code actuel ({', '.join(differentes)}) : "
                      "à rejouer avec le commit de la simulation.")
        else:
            seeds = lire_json(FICHIER_SEEDS)[: args.parties]
            parties = rejouer_checkpoints(checkpoints, seeds)
            resumes = [resumer_parties(p) for p in parties]
            noms = [nommer_build(s["recompenses_par_partie"])[0] for s in resumes]
            graphe_recompenses(analyses, resumes, noms, dossier_sortie / "recompenses.png")
            graphe_par_etage(resumes[-1], analyses[-1]["generation"], dossier_sortie / "recompenses_par_etage.png")
            with open(dossier_sortie / "parties_rejouees.json", "w", encoding="utf-8") as f:
                json.dump(parties, f, ensure_ascii=False, indent=1)
    if raison:
        print(f"Pas de rejeu : {raison}")

    rapport = ecrire_rapport(dossier, dossier_sortie, analyses, resumes, raison)
    print(f"Rapport : {rapport}")


if __name__ == "__main__":
    main()
