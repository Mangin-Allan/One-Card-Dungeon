import json
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from ocd_lib.actions.player_actions.BarbarianAction import BarbarianAction
from ocd_lib.actions.player_actions.WitchAction import WitchAction
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from ocd_lib.state.StateWin import StateWin

from convertor import features_differentes
from genetic_trainer import (
    MAP_PATH,
    MAX_TOURS_PAR_ETAGE,
    PLANIFIER_DES,
    choisir_des_par_planification,
    choisir_meilleure_action,
    classe_entrainement,
    creer_action_lancer_des,
    creer_joueur_solo,
    generer_actions_etage,
    planifier_tour_complet,
    semer_partie,
)

BASE_GRIDS = GridLoader().load(MAP_PATH)


def _simuler_partie_detaillee(
    args: tuple[np.ndarray, np.ndarray, np.ndarray, int, str]
) -> dict:
    """Joue une partie complète sur une seed donnée, avec la classe donnée, et retourne son issue détaillée."""
    w_dices, w_action, w_reward, seed, classe = args
    semer_partie(seed)

    player = creer_joueur_solo(classe)
    board = Board(BASE_GRIDS, [player], 0)
    gm = GameManager(board)

    etage_courant = 0
    tours_etage = 0
    tours_totaux = 0
    timeout = False
    plan_du_tour = None

    while True:
        state = gm.state
        if isinstance(state, (StateWin, StateGameOver)):
            break

        idx_map = gm.board.current_map_index or 0
        if idx_map != etage_courant:
            etage_courant = idx_map
            tours_etage = 0

        if tours_etage > MAX_TOURS_PAR_ETAGE:
            timeout = True
            break

        if isinstance(state, StateMonster):
            gm.next()
        elif isinstance(state, StateRollDice):
            tours_etage += 1
            tours_totaux += 1
            if 0 not in state.players_rolled_dice:
                gm.execute(creer_action_lancer_des(0))
            gm.next()
        elif PLANIFIER_DES and isinstance(state, StateAssignDice):
            phase_des, plan_du_tour = choisir_des_par_planification(gm, w_dices, w_action, w_reward)
            for action in phase_des:
                gm.execute(action)
            # Après une relance, les nouveaux dés sont choisis au passage suivant
            if not (phase_des and isinstance(phase_des[-1], (WitchAction, BarbarianAction))):
                gm.next()
        elif isinstance(state, (StateAssignDice, StateEndLvl)):
            actions = generer_actions_etage(gm)
            if actions:
                action, _ = choisir_meilleure_action(gm, actions, w_dices, w_action, w_reward)
                if action is not None:
                    gm.execute(action)
            gm.next()
        elif isinstance(state, StatePlayer):
            plan_prevu, plan_du_tour = plan_du_tour, None
            current_map = gm.board.current_map
            if current_map is not None and not all(m.hp <= 0 for m in current_map.monsters):
                sequence_actions = (
                    plan_prevu
                    if plan_prevu is not None
                    else planifier_tour_complet(gm, w_dices, w_action, w_reward)
                )
                for action in sequence_actions:
                    gm.execute(action)
            gm.next()

    victoire = isinstance(gm.state, StateWin)
    etage_num = (gm.board.current_map_index or 0) + 1  # 1 à 12

    if victoire:
        issue = "victory"
    elif timeout:
        issue = "timeout"
    else:
        issue = "death"

    return {
        "issue": issue,
        "etage": etage_num,
        "tours": tours_totaux,
    }


def _formater_nom_strategie(chemin: Path, index: int, noms_existants: set[str]) -> str:
    """Construit un libellé lisible (ex: simulation_001/best_genome) sans collision."""
    nom = f"{chemin.parent.name}/{chemin.stem}" if chemin.parent.name else chemin.stem
    if nom in noms_existants:
        nom = f"{nom}_{index}"
    noms_existants.add(nom)
    return nom


def comparer_genomes_json(
    chemins_json: list[str | Path] | dict[str, str | Path],
    nb_parties: int = 200,
    seed_base: int = 12345,
    fichier_sortie_md: str | Path | None = "comparaison_strategies.md",
) -> list[dict]:
    """
    Compare plusieurs génomes JSON sur exactement les mêmes `nb_parties` seeds.
    `chemins_json` peut être une liste de chemins ou un dict `{nom_custom: chemin}`.
    """
    if isinstance(chemins_json, dict):
        entries = [(nom, Path(p)) for nom, p in chemins_json.items()]
    else:
        noms_vus: set[str] = set()
        entries = [
            (_formater_nom_strategie(Path(p), i, noms_vus), Path(p))
            for i, p in enumerate(chemins_json, start=1)
        ]

    rng = random.Random(seed_base)
    seeds_communes = [rng.randint(0, 10_000_000) for _ in range(nb_parties)]

    stats_strategies: list[dict] = []

    with ProcessPoolExecutor() as executor:
        for nom, chemin in entries:
            data = json.loads(chemin.read_text(encoding="utf-8"))
            differentes = features_differentes(data.get("features"))
            if differentes:
                raise ValueError(
                    f"{chemin} : features différentes du code actuel ({', '.join(differentes)}), "
                    "à rejouer avec le commit de sa simulation."
                )
            w_dices = np.array(data["weights_dices"], dtype=np.float32)
            w_action = np.array(data["weights_action"], dtype=np.float32)
            w_reward = np.array(data["weights_reward"], dtype=np.float32)
            # La classe pour laquelle le génome a été entraîné, sinon celle du lancement (OCD_CLASSE)
            classe = data.get("classe", classe_entrainement())

            taches = [(w_dices, w_action, w_reward, s, classe) for s in seeds_communes]
            resultats = list(executor.map(_simuler_partie_detaillee, taches))

            nb_victoires = sum(1 for r in resultats if r["issue"] == "victory")
            nb_morts = sum(1 for r in resultats if r["issue"] == "death")
            nb_timeouts = sum(1 for r in resultats if r["issue"] == "timeout")
            etage_moyen = float(
                np.mean([13 if r["issue"] == "victory" else r["etage"] for r in resultats])
            )

            stats_strategies.append({
                "nom": nom,
                "chemin": str(chemin),
                "generation": data.get("generation", "?"),
                "nb_victoires": nb_victoires,
                "taux_victoire": (nb_victoires / nb_parties) * 100.0,
                "nb_morts": nb_morts,
                "nb_timeouts": nb_timeouts,
                "etage_moyen": min(12.0, etage_moyen),
                "tours_moyens": float(np.mean([r["tours"] for r in resultats])),
                "morts_par_niveau": Counter(
                    r["etage"] for r in resultats if r["issue"] == "death"
                ),
                "timeouts_par_niveau": Counter(
                    r["etage"] for r in resultats if r["issue"] == "timeout"
                ),
            })

    stats_strategies.sort(
        key=lambda s: (s["taux_victoire"], s["etage_moyen"]),
        reverse=True,
    )

    lignes = [
        f"# Comparaison de {len(stats_strategies)} stratégies ({nb_parties} parties — seeds identiques)",
        "",
        "## 1. Classement général",
        "",
        "| Rang | Stratégie | Gen | Victoires | % Victoire | Morts | Timeouts | Étage moyen | Tours moy. |",
        "| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for rang, s in enumerate(stats_strategies, start=1):
        lignes.append(
            f"| {rang} | `{s['nom']}` | {s['generation']} | "
            f"{s['nb_victoires']}/{nb_parties} | **{s['taux_victoire']:.1f} %** | "
            f"{s['nb_morts']} | {s['nb_timeouts']} | "
            f"{s['etage_moyen']:.2f} | {s['tours_moyens']:.1f} |"
        )

    lignes.extend([
        "",
        "## 2. Morts par niveau (et timeouts entre parenthèses)",
        "",
    ])

    entete_niveaux = "| Niveau | Monstre | " + " | ".join(f"`{s['nom']}`" for s in stats_strategies) + " |"
    sep_niveaux = "| :---: | :--- | " + " | ".join(":---:" for _ in stats_strategies) + " |"
    lignes.extend([entete_niveaux, sep_niveaux])

    for idx_grille, grid in enumerate(BASE_GRIDS, start=1):
        nom_monstre = grid.monster.name
        cellules = []
        for s in stats_strategies:
            m = s["morts_par_niveau"][idx_grille]
            t = s["timeouts_par_niveau"][idx_grille]
            pct = (m / nb_parties) * 100.0
            cellule = f"{m} ({pct:.0f}%)" + (f" [+{t}T]" if t > 0 else "")
            cellules.append(cellule)
        lignes.append(f"| {idx_grille:02d} | {nom_monstre} | " + " | ".join(cellules) + " |")

    rapport = "\n".join(lignes)
    print(rapport)

    if fichier_sortie_md is not None:
        out = Path(fichier_sortie_md)
        out.write_text(rapport, encoding="utf-8")
        print(f"\nRapport comparatif sauvegardé dans : {out}")

    return stats_strategies


if __name__ == "__main__":
    if len(sys.argv) > 1:
        comparer_genomes_json(sys.argv[1:], nb_parties=200)
    else:
        comparer_genomes_json(
            {
                "Run_1_el": "simulations/simulation_006/best_genome.json",
                "Run_2_do": "simulations/simulation_008/best_genome.json",
            },
            nb_parties=200,
        )