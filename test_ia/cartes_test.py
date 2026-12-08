"""
Cartes de test : de nouvelles dispositions de salles pour mesurer nos génomes sur des cartes jamais vues.

Les génomes sont entraînés et vérifiés sur la même carte Medium (solo et duo) : un bon score peut venir du
plan des salles appris par cœur. Ces cartes ne changent QUE la disposition (murs, cases d'apparition du
joueur et des monstres). Les monstres, leur ordre, leurs stats et leur nombre par salle sont ceux de la
carte d'entraînement, recopiés salle par salle : un écart de victoires vient donc du plan, pas de la
difficulté.

Les salles sont dessinées à la main ci-dessous : « . » case libre, « # » mur, « M » apparition d'un
monstre, « P » apparition d'un joueur. Chaque salle est vérifiée : toutes les cases libres reliées, le
nombre de monstres et de joueurs de la carte d'entraînement, aucun monstre à moins de 4 cases (distance
de Manhattan) d'un joueur au départ.

    python test_ia/cartes_test.py       # vérifie les salles et écrit test_ia/cartes_test/<mode>/<Carte>.json
"""

import json
from collections import deque
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DOSSIER_ENTRAINEMENT = RACINE / "ocd_lib/src/ocd_lib/loaders/difficultyLevel"
DOSSIER_TEST = Path(__file__).resolve().parent / "cartes_test"
DISTANCE_MIN = 4

SOLO = {
    "Test1": [
        ["P....", ".#.#.", ".....", ".#.#.", "..M.M"],
        ["M...M", ".#.#.", "..#..", ".....", "..P.."],
        ["....M", ".##..", ".....", "..##.", "P...."],
        [".....", ".#.#.", "M...P", ".#.#.", "....."],
        ["M.M.M", ".....", "#.#.#", ".....", "..P.."],
        ["P...M", ".#...", "...#M", ".#...", "M...."],
        ["..M..", ".#.#.", "M...#", ".#...", "....P"],
        ["P..#M", "...#.", ".....", ".#...", "M...."],
        ["M...M", "..#..", "M.#.M", ".....", "..P.."],
        ["....P", ".#.#.", "M.M..", ".#.#.", "M...M"],
        [".#M#.", ".....", "M.#.M", ".....", "..P.."],
        ["M...M", ".#.#.", "..M..", "#...#", "P...."],
    ],
    "Test2": [
        ["..P..", "#...#", ".#.#.", ".....", "M...M"],
        ["P#...", ".#.M.", ".#...", "...#.", "..M.."],
        ["P....", "####.", ".....", ".####", "....M"],
        ["M....", ".#.#.", "..#..", ".#.#.", "....P"],
        ["M...M", ".#.#.", "...M.", "#...#", ".P..."],
        ["..M..", "M#.#M", ".....", ".#.#.", "..P.."],
        ["P.#..", "..#.M", ".....", "..#..", ".M#.."],
        ["....M", ".##..", "P....", ".##..", "....M"],
        ["M.M.M", ".#.#.", ".....", "#.#.#", "P...M"],
        ["M#..M", ".#...", "..M#.", "...#.", "P...M"],
        ["..P..", ".#.#.", ".....", "##.##", "M.M.M"],
        ["M...P", "..#..", ".....", "..#..", "M...M"],
    ],
}

DUO = {
    "Test1": [
        ["P.....P", ".#...#.", "...#...", ".#...#.", ".......", "..#.#..", "M..M..M"],
        ["M.....M", ".#.#.#.", ".......", "#.#M#.#", ".......", ".#...#.", ".P...P."],
        ["...M...", ".#.#.#.", ".......", "P#...#P", ".......", ".#.#.#.", "...M..."],
        ["P.....P", ".##.##.", ".......", "...#...", ".......", ".##.##.", ".M...M."],
        ["M.M.M.M", ".......", "#.#.#.#", "...M...", ".......", ".#...#.", "P.....P"],
        ["P......", ".#.#.#.", "...M...", ".M...M.", "...M...", ".#.#.#.", "......P"],
        [".......", ".#M#M#.", ".......", "#.#.#.#", ".......", "...M...", "P.....P"],
        ["M.....M", "...#...", ".#...#.", "...M...", ".#...#.", "...#...", "P.....P"],
        ["M.M.M.M", ".......", "M#.#.#M", ".......", "..#M#..", ".......", "P.....P"],
        ["P.....P", ".#...#.", ".......", "..#.#..", "M.....M", ".#.#.#.", "M.M.M.M"],
        ["...P...", "M#...#.", ".......", "M.#.#.M", ".......", ".#...#M", "...P..."],
        ["M.....M", ".#.#.#.", ".......", "#..M..#", "...M...", ".#...#.", ".P...P."],
    ],
    "Test2": [
        [".P...P.", "##.#.##", ".......", ".#...#.", ".......", ".#.#.#.", "M..M..M"],
        ["M.....P", "..#.#..", ".#...#.", "...M...", ".#...#.", "..#.#..", "P.....M"],
        ["P.#.#.P", "..#.#..", ".......", "##...##", ".......", "..#.#..", "M.#.#.M"],
        ["...M...", ".#####.", ".......", "P.....P", ".......", ".#####.", "...M..."],
        ["P.....P", ".#.#.#.", ".......", "..#.#..", "M..M..M", ".#...#.", "..M.M.."],
        ["M..M..M", ".#...#.", "...M...", "#.#.#.#", ".......", ".#...#.", "..P.P.."],
        ["M.....M", "##.#.##", ".......", ".#.M.#.", ".......", "##.#.##", "P.....P"],
        ["P...#.M", ".#..#..", ".#.....", ".#..#M.", "....#..", ".##....", "P....M."],
        ["M.M.M.M", ".#...#.", "M..#..M", ".#...#.", "...M...", "..#.#..", ".P...P."],
        [".P...P.", "#.#.#.#", ".......", "M.#.#.M", ".......", ".#.#.#.", "M.M.M.M"],
        ["P.....P", "..#.#..", ".#...#.", "...#...", ".M...M.", "..#.#..", "M.....M"],
        ["M.....M", "#.#.#.#", ".......", ".#.M.#.", "...M...", ".#.#.#.", "P.....P"],
    ],
}

MODES = {"onePlayer": SOLO, "twoPlayer": DUO}


def cases(salle: list[str], lettre: str) -> list[tuple[int, int]]:
    return [(y, x) for y, ligne in enumerate(salle) for x, c in enumerate(ligne) if c == lettre]


def erreurs_salle(salle: list[str], taille: int, monstres: int, joueurs: int) -> list[str]:
    """Ce qui ne va pas dans une salle dessinée (liste vide si elle est valide)."""
    if len(salle) != taille or any(len(ligne) != taille for ligne in salle):
        return [f"la salle doit faire {taille}x{taille}"]
    if any(c not in ".#MP" for ligne in salle for c in ligne):
        return ["caractère inconnu (seulement . # M P)"]
    erreurs = []
    if len(cases(salle, "M")) != monstres:
        erreurs.append(f"{len(cases(salle, 'M'))} monstres au lieu de {monstres}")
    if len(cases(salle, "P")) != joueurs:
        erreurs.append(f"{len(cases(salle, 'P'))} joueurs au lieu de {joueurs}")
    libres = {(y, x) for y, ligne in enumerate(salle) for x, c in enumerate(ligne) if c != "#"}
    depart = next(iter(libres))
    vues, file = {depart}, deque([depart])
    while file:
        y, x = file.popleft()
        for voisin in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if voisin in libres and voisin not in vues:
                vues.add(voisin)
                file.append(voisin)
    if vues != libres:
        erreurs.append(f"{len(libres - vues)} case(s) libre(s) inaccessible(s)")
    for py, px in cases(salle, "P"):
        for my, mx in cases(salle, "M"):
            if abs(py - my) + abs(px - mx) < DISTANCE_MIN:
                erreurs.append(f"monstre ({my},{mx}) à moins de {DISTANCE_MIN} cases du joueur ({py},{px})")
    return erreurs


def construire(mode: str, nom: str) -> dict:
    """La carte de test au format des cartes du jeu, avec les monstres de la carte Medium d'entraînement."""
    entrainement = json.loads((DOSSIER_ENTRAINEMENT / mode / "DifficultyMapMedium.json").read_text(encoding="utf-8"))
    grilles = []
    problemes = []
    for numero, (salle, modele) in enumerate(zip(MODES[mode][nom], entrainement["grids"]), start=1):
        tuiles_modele = modele["tiles"]
        monstres = sum(t["spawn_monster"] for ligne in tuiles_modele for t in ligne)
        joueurs = sum(t["spawn_player"] for ligne in tuiles_modele for t in ligne)
        problemes += [f"{mode} {nom}, salle {numero} : {e}" for e in
                      erreurs_salle(salle, len(tuiles_modele), monstres, joueurs)]
        tuiles = [[{"walkable": c != "#", "spawn_monster": c == "M", "spawn_player": c == "P"} for c in ligne]
                  for ligne in salle]
        grilles.append({"tiles": tuiles, "monster": modele["monster"]})
    if len(MODES[mode][nom]) != len(entrainement["grids"]):
        problemes.append(f"{mode} {nom} : {len(MODES[mode][nom])} salles au lieu de {len(entrainement['grids'])}")
    if problemes:
        raise ValueError("\n".join(problemes))
    return {"grids": grilles}


def chemin_carte(mode: str, nom: str) -> Path:
    return DOSSIER_TEST / mode / f"{nom}.json"


def main() -> None:
    for mode, cartes in MODES.items():
        for nom in cartes:
            chemin = chemin_carte(mode, nom)
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_text(json.dumps(construire(mode, nom), indent=1), encoding="utf-8")
            print(f"{chemin.relative_to(RACINE)} : 12 salles vérifiées")


if __name__ == "__main__":
    main()
