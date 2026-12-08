"""
Les IA du jeu sur des cartes jamais vues : victoires sur la carte d'entraînement et sur les cartes de test.

Les génomes sont ceux que le jeu charge (ocd_lib.ai.Genome) : un génome par classe en solo, un couple par
classe en duo, chacun avec ses propres réglages de vecteur. Les parties sont jouées par le bot du jeu,
sur les mêmes seeds pour toutes les cartes : seule la disposition des salles change (voir cartes_test.py).
Une IA qui a appris le jeu, et pas le plan des salles, doit garder à peu près le même taux de victoires.

    python test_ia/test_cartes.py                    # solo et duo, 50 parties par carte
    python test_ia/test_cartes.py --mode duo --parties 100
    python test_ia/test_cartes.py --classes Barbarian Witch
"""

import argparse
import json
import os
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "test_ia"))
os.chdir(RACINE)  # les cartes des modules d'entraînement sont lues depuis la racine du dépôt

import cartes_test

CLASSES = ["Barbarian", "Witch", "Ranger", "PlayerBase"]
MODES = {"solo": "onePlayer", "duo": "twoPlayer"}
FICHIER_SEEDS = RACINE / "simulations/seeds_duel_005_006.json"
SORTIE = RACINE / "simulations/test_cartes/rapport_test_cartes.md"


def cartes(mode: str) -> dict[str, Path]:
    """La carte d'entraînement puis les cartes de test du mode, par nom affiché."""
    dossier = MODES[mode]
    resultat = {"Entraînement": cartes_test.DOSSIER_ENTRAINEMENT / dossier / "DifficultyMapMedium.json"}
    for nom in cartes_test.MODES[dossier]:
        resultat[nom] = cartes_test.chemin_carte(dossier, nom)
    return resultat


def statistiques(**partie: object) -> dict:
    """Passée comme fitness à duo.jouer_partie_bots : renvoie les statistiques de la partie."""
    return partie


def jouer(args: tuple[str, str, str, str, int]) -> dict:
    """Tâche d'un worker : une partie d'une classe sur une carte, jouée par le bot du jeu."""
    mode, classe, nom_carte, chemin, seed = args
    import duo
    import genetic_trainer as gt
    from ocd_lib.ai.Genome import Genome
    from ocd_lib.loaders.GridLoader import GridLoader

    cle = f"{mode}/{nom_carte}"
    if cle not in duo.GRILLES_DUO:
        duo.GRILLES_DUO[cle] = GridLoader().load(chemin)
    if mode == "solo":
        sieges = [(Genome.for_player(classe), classe)]
    else:
        sieges = [(Genome.for_duo_player(classe, siege), classe) for siege in range(2)]
    stats = duo.jouer_partie_bots(sieges, seed, cle, gt.MAX_TOURS_PAR_ETAGE, statistiques)
    return {"mode": mode, "classe": classe, "carte": nom_carte, "seed": seed,
            "gagne": bool(stats["won"]), "etages": stats["levels_cleared"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["solo", "duo", "tous"], default="tous")
    parser.add_argument("--parties", type=int, default=50, help="Parties par classe et par carte (défaut : 50)")
    parser.add_argument("--classes", nargs="+", choices=CLASSES, default=CLASSES)
    args = parser.parse_args()

    modes = list(MODES) if args.mode == "tous" else [args.mode]
    seeds = json.loads(FICHIER_SEEDS.read_text(encoding="utf-8"))[: args.parties]
    taches = [(mode, classe, nom, str(chemin), seed)
              for mode in modes for classe in args.classes for nom, chemin in cartes(mode).items() for seed in seeds]
    nb_workers = max(1, (os.cpu_count() or 2) - 1)
    print(f"{len(taches)} parties sur {nb_workers} processus...")
    debut = time.time()
    parties = []
    with ProcessPoolExecutor(max_workers=nb_workers, initializer=os.nice, initargs=(10,)) as executor:
        for n, partie in enumerate(executor.map(jouer, taches, chunksize=1), start=1):
            parties.append(partie)
            if n % 50 == 0 or n == len(taches):
                print(f"  {n}/{len(taches)} ({time.time() - debut:.0f} s)")

    lignes = ["# Les IA du jeu sur des cartes jamais vues\n",
              (f"{args.parties} parties par classe et par carte, mêmes seeds partout. Seule la disposition des salles "
              "change entre les cartes (monstres, ordre, stats et nombre identiques : `test_ia/cartes_test.py`).\n"),
              ("**Écart** : victoires sur la moins bonne carte de test, moins victoires sur la carte d'entraînement. "
              f"Sur {args.parties} parties, un écart de moins de ~15 points peut venir des dés.\n")]
    for mode in modes:
        noms = list(cartes(mode))
        lignes.append(f"## {'Solo' if mode == 'solo' else 'Duo (couples du jeu)'}\n")
        lignes.append("| Classe | " + " | ".join(noms) + " | Écart |")
        lignes.append("| :--- |" + " :---: |" * (len(noms) + 1))
        for classe in args.classes:
            cellules, taux = [], {}
            for nom in noms:
                p = [x for x in parties if x["mode"] == mode and x["classe"] == classe and x["carte"] == nom]
                taux[nom] = 100 * sum(x["gagne"] for x in p) / len(p)
                cellules.append(f"{taux[nom]:.0f} % ({statistics.mean(x['etages'] for x in p):.1f} ét.)")
            ecart = min(taux[n] for n in noms[1:]) - taux["Entraînement"]
            lignes.append(f"| {classe} | " + " | ".join(cellules) + f" | {ecart:+.0f} pts |")
        lignes.append("")
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text("\n".join(lignes), encoding="utf-8")
    (SORTIE.parent / "parties_test_cartes.json").write_text(json.dumps(parties, indent=1), encoding="utf-8")
    print("\n".join(lignes))
    print(f"Rapport : {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
