"""
Suivi de la stratégie d'une simulation duo : deux génomes par individu (ouvreur, finisseur).

evolution_strategie.py ne lit qu'un génome par individu et ne joue que des parties solo. Ce script
lit les deux génomes de chaque couple et rejoue des parties à deux pour mesurer, joueur par joueur :
- ses récompenses et le dé qu'il met le plus haut (attaque, défense, déplacement) ;
- son rôle en combat : part des dégâts encaissés, des monstres qui le visent en premier, des monstres
  tués, et ses morts ;
- la distance entre les deux joueurs, et les victoires gagnées avec un joueur mort.
Il lit aussi les poids de chaque siège : build, style de combat (mêmes indicateurs qu'en solo) et les
14 poids coopération.

Les parties sont jouées avec la même boucle que l'entraînement (duo.jouer_partie_bots), recopiée ici
avec des mesures en plus, pour ne pas toucher au code d'entraînement.

Usage (depuis la racine du dépôt, avec le venv) :
    python test_ia/evolution_strategie_duo.py simulations/duo/simulation_030
    python test_ia/evolution_strategie_duo.py simulations/duo/simulation_030 --parties 60
    python test_ia/evolution_strategie_duo.py simulations/duo/simulation_030 --comparer simulations/duo/simulation_026
    python test_ia/evolution_strategie_duo.py simulations/duo/simulation_030 --sans-rejeu
"""

import os

os.environ["OCD_MODE"] = "duo"  # avant tout import du convertor : il fixe la taille du vecteur à l'import

import argparse
import json
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import evolution_strategie as solo
import matplotlib.pyplot as plt
import numpy as np

RACINE = solo.RACINE
ROLES = ["Ouvreur", "Finisseur"]
COULEURS_ROLES = ["#4c78a8", "#f58518"]
DES = {"move": "Déplacement", "attaque": "Attaque", "defense": "Défense"}

POIDS_COOPERATION = {
    "partner_threat": "Menace sur l'équipier",
    "partner_lethal": "Équipier en danger de mort",
    "team_lethal": "Les deux en danger de mort",
    "targeted_share": "Monstres qui me visent en premier",
    "shared_targets": "Monstres à portée des deux",
    "partner_finishers": "Monstres que l'équipier peut achever",
    "partner_distance": "Distance à l'équipier",
    "alone_damage": "Seul : dégâts reçus",
    "alone_threat": "Seul : menace",
    "alone_lethal": "Seul : danger de mort",
    "team_pierce_chance": "Récompense : percer en équipe",
    "team_tank_chance": "Récompense : encaisser en équipe",
    "team_clear_time": "Récompense : durée de l'étage à deux",
    "build_similarity": "Récompense : builds semblables",
}


# --------------------------------------------------------------------------------------------
# Lecture des génomes
# --------------------------------------------------------------------------------------------

def siege(checkpoint: dict, numero: int) -> dict:
    """Le checkpoint vu comme une population solo : le génome du siège `numero` de chaque couple."""
    return {
        **checkpoint,
        "individuals": [{"rank": ind["rank"], **ind["joueurs"][numero]} for ind in checkpoint["individuals"]],
    }


def poids_cooperation(checkpoint: dict) -> list[dict[str, dict]]:
    """Pour chaque siège : poids coopération du meilleur couple et moyenne ± écart-type du top N."""
    resultat = []
    for numero in range(2):
        vue = siege(checkpoint, numero)
        individus = sorted(vue["individuals"], key=lambda ind: ind["rank"])

        def lire(ind: dict, vue: dict = vue) -> dict[str, float]:
            return solo.poids_par_nom(vue, ind) | solo.poids_par_nom(vue, ind, "weights_reward")

        meilleur, top = lire(individus[0]), [lire(ind) for ind in individus[: solo.TOP_N]]
        resultat.append({
            nom: {
                "meilleur": meilleur.get(nom),
                "moyenne": float(np.mean([p[nom] for p in top if nom in p])) if nom in meilleur else None,
                "ecart": float(np.std([p[nom] for p in top if nom in p])) if nom in meilleur else None,
            }
            for nom in POIDS_COOPERATION
        })
    return resultat


def couple_record(checkpoint: dict) -> list[float]:
    return min(checkpoint["individuals"], key=lambda ind: ind["rank"])["weights"]


# --------------------------------------------------------------------------------------------
# Parties rejouées, avec des mesures par joueur
# --------------------------------------------------------------------------------------------

def jouer_partie_mesuree(args: tuple[str, list[float], int, str]) -> dict:
    """Tâche d'un worker : une partie du couple, sur le Medium duo, avec les mesures de chaque joueur."""
    etiquette, poids, seed, classe = args
    sys.path.insert(0, str(RACINE / "test_ia"))
    os.chdir(RACINE)
    import random

    import duo
    import genetic_trainer as gt
    from ocd_lib.actions.RewardHpAction import RewardHpAction
    from ocd_lib.actions.RewardStatAction import RewardStatAction
    from ocd_lib.actions.RollDiceAction import RollDiceAction
    from ocd_lib.ai.BotPlayer import BotPlayer
    from ocd_lib.ai.TurnPlanner import REFUSED_ACTION
    from ocd_lib.factory.PlayerFactory import PlayerFactory
    from ocd_lib.managers.CoopTurn import CoopTurn
    from ocd_lib.managers.GameManager import GameManager
    from ocd_lib.managers.VerifManager import VerifManager
    from ocd_lib.models.board.Board import Board
    from ocd_lib.state.StateAssignDice import StateAssignDice
    from ocd_lib.state.StateEndLvl import StateEndLvl
    from ocd_lib.state.StateGameOver import StateGameOver
    from ocd_lib.state.StateMonster import StateMonster
    from ocd_lib.state.StatePlayer import StatePlayer
    from ocd_lib.state.StateRollDice import StateRollDice
    from ocd_lib.state.StateWin import StateWin

    random.seed(seed)
    np.random.seed(seed)
    genomes = [duo.genome_duo(membre) for membre in np.split(np.array(poids, dtype=np.float32), 2)]
    players = [PlayerFactory.create_default(classe) for _ in genomes]
    gm = GameManager(Board(duo.GRILLES_DUO["Medium"], players, 0))
    tour = CoopTurn(gm)
    bots = [BotPlayer(genome, index) for index, genome in enumerate(genomes)]
    for index, bot in enumerate(bots):
        bot.planner.rng.seed(seed * 2 + index)

    mesures = [
        {"recompenses": [], "des": Counter(), "degats_subis": 0, "degats_infliges": 0, "tues": 0, "vise": 0,
         "morts": [], "tours_mort": 0}
        for _ in players
    ]
    distances: list[float] = []
    etage_courant = tours_etage = tours_totaux = 0
    monstres_tues = degats_infliges = degats_subis = 0
    vivants_prec = [True, True]

    while not isinstance(gm.state, (StateWin, StateGameOver)):
        etage = gm.board.current_map_index or 0
        if etage != etage_courant:
            etage_courant, tours_etage = etage, 0
        if tours_etage > gt.MAX_TOURS_PAR_ETAGE:
            break
        state = gm.state

        if isinstance(state, StateMonster):
            tour.end_turn(0)
        elif isinstance(state, StateRollDice):
            tours_etage += 1
            tours_totaux += 1
            for index, p in enumerate(gm.board.players):
                if p.hp <= 0:
                    mesures[index]["tours_mort"] += 1
            for index in tour.alive_players():
                tour.execute(RollDiceAction(index))
        elif isinstance(state, StateAssignDice):
            joueur = next(index for index in tour.alive_players() if tour.waits_for(index))
            actions = bots[joueur].choose_dice(gm)
            if not actions:
                raise RuntimeError("Le bot n'a trouvé aucune assignation des dés.")
            for action in actions:
                tour.execute(action)
        elif isinstance(state, StatePlayer):
            joueur = tour.active_player
            current_map = gm.board.current_map
            assert current_map is not None
            moi = gm.board.players[joueur]
            bonus = {"move": moi.move_total - moi.move, "attaque": moi.attack_total - moi.attack,
                     "defense": moi.defense_total - moi.defense}
            mesures[joueur]["des"][max(bonus, key=lambda k: bonus[k])] += 1
            pv_avant = sum(max(0, m.hp) for m in current_map.monsters)
            vivants_avant = sum(1 for m in current_map.monsters if m.hp > 0)
            for action in bots[joueur].turn_plan(gm):
                try:
                    tour.execute(action)
                except REFUSED_ACTION:
                    break
            infliges = max(0, pv_avant - sum(max(0, m.hp) for m in current_map.monsters))
            tues = max(0, vivants_avant - sum(1 for m in current_map.monsters if m.hp > 0))
            mesures[joueur]["degats_infliges"] += infliges
            mesures[joueur]["tues"] += tues
            degats_infliges += infliges
            monstres_tues += tues
            a, b = gm.board.players
            if a.hp > 0 and b.hp > 0:
                d = VerifManager.optimal_travel(a.posx, a.posy, b.posx, b.posy, current_map)
                if d != float("inf"):
                    distances.append(float(d) / 2)  # un pas orthogonal coûte 2
            cibles = Counter(VerifManager.more_close_player(m, current_map) for m in current_map.monsters if m.hp > 0)
            pv = [max(0, p.hp) for p in gm.board.players]
            tour.end_turn(joueur)
            if isinstance(gm.state, StateMonster) or any(
                max(0, p.hp) < avant for p, avant in zip(gm.board.players, pv)
            ):  # les monstres viennent de jouer
                for index in range(len(players)):
                    mesures[index]["vise"] += cibles.get(index, 0)
            for index, (p, avant) in enumerate(zip(gm.board.players, pv)):
                perte = max(0, avant - max(0, p.hp))
                mesures[index]["degats_subis"] += perte
                degats_subis += perte
                if vivants_prec[index] and p.hp <= 0:
                    mesures[index]["morts"].append((gm.board.current_map_index or 0) + 1)
                vivants_prec[index] = p.hp > 0
        elif isinstance(state, StateEndLvl):
            for index in range(len(players)):
                if tour.waits_for(index):
                    action = bots[index].choose_reward(gm) or RewardHpAction(index)
                    if isinstance(action, RewardHpAction):
                        mesures[index]["recompenses"].append("soin")
                    elif isinstance(action, RewardStatAction):
                        for stat, nom in (("move", "move"), ("attack", "attaque"), ("defense", "defense"),
                                          ("range", "portee")):
                            if getattr(action, stat, 0):
                                mesures[index]["recompenses"].append(nom)
                    tour.execute(action)
            vivants_prec = [p.hp > 0 for p in gm.board.players]

    gagne = isinstance(gm.state, StateWin)
    etage_atteint = gm.board.current_map_index or 0
    fitness = gt.compute_fitness(
        levels_cleared=etage_atteint + 1 if gagne else etage_atteint,
        monsters_killed=monstres_tues,
        total_damage_dealt=degats_infliges,
        total_damage_taken=degats_subis,
        turns_played=tours_totaux,
        hp_remaining=sum(max(0, p.hp) for p in gm.board.players),
        max_hp=sum(p.max_hp for p in gm.board.players),
        won=gagne,
    )
    for index, p in enumerate(gm.board.players):
        mesures[index]["des"] = dict(mesures[index]["des"])
        mesures[index]["stats_finales"] = {"move": p.move, "attaque": p.attack, "defense": p.defense, "portee": p.range}
    return {
        "etiquette": etiquette,
        "seed": seed,
        "fitness": fitness,
        "gagne": gagne,
        "gagne_avec_un_mort": gagne and any(p.hp <= 0 for p in gm.board.players),
        "etages": etage_atteint + 1 if gagne else etage_atteint,
        "tours": tours_totaux,
        "distance_moyenne": statistics.mean(distances) if distances else None,
        "joueurs": mesures,
    }


def rejouer(couples: dict[str, list[float]], seeds: list[int], classe: str) -> dict[str, list[dict]]:
    taches = [(etiquette, poids, seed, classe) for etiquette, poids in couples.items() for seed in seeds]
    resultats: dict[str, list[dict]] = {etiquette: [] for etiquette in couples}
    nb_workers = max(1, (os.cpu_count() or 2) - 1)
    debut = time.time()
    print(f"Rejeu de {len(taches)} parties à deux sur {nb_workers} processus...")
    with ProcessPoolExecutor(max_workers=nb_workers, initializer=os.nice, initargs=(10,)) as executor:
        for n, r in enumerate(executor.map(jouer_partie_mesuree, taches, chunksize=1), start=1):
            resultats[r["etiquette"]].append(r)
            if n % 20 == 0 or n == len(taches):
                print(f"  {n}/{len(taches)} parties ({time.time() - debut:.0f} s)")
    return resultats


def part(valeurs: list[float]) -> list[float]:
    total = sum(valeurs)
    return [v / total if total else 0.0 for v in valeurs]


def resumer(parties: list[dict]) -> dict:
    nb = len(parties)
    joueurs = []
    for index in range(2):
        mesures = [p["joueurs"][index] for p in parties]
        recompenses = Counter(r for m in mesures for r in m["recompenses"])
        des = Counter()
        for m in mesures:
            des.update(m["des"])
        joueurs.append({
            "recompenses_par_partie": {r: recompenses[r] / nb for r in solo.RECOMPENSES},
            "des": {d: des[d] / max(1, sum(des.values())) for d in DES},
            "degats_subis": sum(m["degats_subis"] for m in mesures) / nb,
            "degats_infliges": sum(m["degats_infliges"] for m in mesures) / nb,
            "tues": sum(m["tues"] for m in mesures) / nb,
            "vise": sum(m["vise"] for m in mesures) / nb,
            "morts": sum(len(m["morts"]) for m in mesures) / nb,
            "etages_morts": Counter(e for m in mesures for e in m["morts"]),
            "tours_mort": sum(m["tours_mort"] for m in mesures) / nb,
            "stats_finales": {s: statistics.mean(m["stats_finales"][s] for m in mesures)
                              for s in ("move", "attaque", "defense", "portee")},
        })
    for cle in ("degats_subis", "tues", "vise", "degats_infliges"):
        for j, valeur in zip(joueurs, part([j[cle] for j in joueurs])):
            j[f"part_{cle}"] = valeur
    victoires = sum(p["gagne"] for p in parties)
    distances = [p["distance_moyenne"] for p in parties if p["distance_moyenne"] is not None]
    return {
        "nb_parties": nb,
        "victoires": victoires / nb,
        "victoires_avec_un_mort": sum(p["gagne_avec_un_mort"] for p in parties) / max(1, victoires),
        "etages_moyen": statistics.mean(p["etages"] for p in parties),
        "tours_moyen": statistics.mean(p["tours"] for p in parties),
        "fitness_moyenne": statistics.mean(p["fitness"] for p in parties),
        "distance_moyenne": statistics.mean(distances) if distances else None,
        "joueurs": joueurs,
    }


# --------------------------------------------------------------------------------------------
# Lecture des rôles
# --------------------------------------------------------------------------------------------

def role_combat(j: dict) -> str:
    """Rôle d'un joueur d'après sa part des dégâts encaissés et des monstres tués (seuils de lecture)."""
    encaisse, tue = j["part_degats_subis"], j["part_tues"]
    if encaisse >= 0.6 and tue >= 0.6:
        return "fait tout : encaisse et tue"
    if encaisse >= 0.6:
        return "encaisse (tank)"
    if tue >= 0.6:
        return "tue (attaquant)"
    if encaisse <= 0.4 and tue <= 0.4:
        return "en retrait"
    return "partage le combat"


def de_prefere(j: dict) -> str:
    d = max(j["des"], key=lambda k: j["des"][k])
    return f"{DES[d]} ({j['des'][d]:.0%} des tours)"


# --------------------------------------------------------------------------------------------
# Graphiques
# --------------------------------------------------------------------------------------------

def graphe_recompenses_roles(etiquettes: list[str], resumes: list[dict], sortie: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
    for index, ax in enumerate(axes):
        bas = np.zeros(len(resumes))
        for r in solo.RECOMPENSES:
            v = np.array([s["joueurs"][index]["recompenses_par_partie"][r] for s in resumes])
            ax.bar(etiquettes, v, bottom=bas, color=solo.COULEURS_RECOMPENSES[r], label=solo.NOMS_RECOMPENSES[r])
            bas += v
        for x, (hauteur, s) in enumerate(zip(bas, resumes)):
            nom = solo.nommer_build(s["joueurs"][index]["recompenses_par_partie"])[0]
            ax.text(x, hauteur + 0.1, nom, ha="center", va="bottom", fontsize=8, fontweight="bold")
        solo._style_axes(ax, f"{ROLES[index]} : récompenses par partie", "", "Récompenses par partie" if index == 0 else "")
        ax.tick_params(axis="x", labelsize=8)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(sortie, dpi=120)
    plt.close(fig)


def graphe_roles(etiquettes: list[str], resumes: list[dict], sortie: Path) -> None:
    """Part de l'ouvreur dans chaque mesure de combat (le finisseur a le reste)."""
    mesures = [("part_degats_subis", "Dégâts encaissés"), ("part_vise", "Monstres qui le visent"),
               ("part_tues", "Monstres tués"), ("part_degats_infliges", "Dégâts infligés")]
    fig, ax = plt.subplots(figsize=(11, 4.4))
    x = np.arange(len(etiquettes))
    largeur = 0.8 / len(mesures)
    for k, (cle, nom) in enumerate(mesures):
        v = [s["joueurs"][0][cle] * 100 for s in resumes]
        ax.bar(x + (k - (len(mesures) - 1) / 2) * largeur, v, largeur, label=nom, color=plt.get_cmap("tab10")(k))
    ax.axhline(50, color="black", linewidth=0.8, linestyle="--")
    ax.set_ylim(0, 100)
    ax.set_xticks(x, etiquettes, fontsize=8)
    solo._style_axes(ax, "Part de l'ouvreur dans le combat (50 % = partage égal ; le finisseur a le reste)", "", "%")
    ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1, 0.5))
    fig.tight_layout()
    fig.savefig(sortie, dpi=120)
    plt.close(fig)


def graphe_cooperation(coop: list[dict[str, dict]], generation: int, sortie: Path) -> None:
    noms = list(POIDS_COOPERATION)
    y = np.arange(len(noms))
    fig, ax = plt.subplots(figsize=(10, 6.2))
    for index in range(2):
        moy = [coop[index][n]["moyenne"] or 0.0 for n in noms]
        ec = [coop[index][n]["ecart"] or 0.0 for n in noms]
        ax.barh(y + (index - 0.5) * 0.38, moy, 0.38, xerr=ec, color=COULEURS_ROLES[index], label=ROLES[index],
                error_kw={"elinewidth": 1, "ecolor": "grey"})
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_yticks(y, [POIDS_COOPERATION[n] for n in noms], fontsize=9)
    ax.invert_yaxis()
    solo._style_axes(ax, f"Génération {generation} : poids coopération (moyenne du top {solo.TOP_N}, barre = écart-type)",
                     "Poids (+ = recherché)", "")
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(sortie, dpi=120)
    plt.close(fig)


# --------------------------------------------------------------------------------------------
# Rapport
# --------------------------------------------------------------------------------------------

def ecrire_rapport(dossier: Path, sortie: Path, analyses: list[list[dict]], coops: list[list[dict]],
                   gens: list[int], etiquettes: list[str] | None, resumes: list[dict] | None,
                   raison: str | None) -> Path:
    L = [f"# Stratégie du couple — {dossier.parent.name}/{dossier.name}\n"]
    L.append(f"**Checkpoints :** générations {', '.join(map(str, gens))}  ")
    if resumes:
        L.append(f"**Parties rejouées :** {resumes[0]['nb_parties']} par couple, sur les mêmes seeds Medium duo  ")
    L.append("**Généré par :** `test_ia/evolution_strategie_duo.py`\n")
    L.append("> *(parties)* : mesuré en rejouant le meilleur couple. *(poids)* : lu dans les génomes, une "
             "tendance seulement. Ouvreur = joueur 1, il joue en premier à chaque tour ; finisseur = joueur 2.\n")

    L.append("## 1. En bref\n")
    if resumes and etiquettes:
        for etiquette, s in zip(etiquettes, resumes):
            L.append(f"**{etiquette}** : {s['victoires']:.0%} de victoires, {s['etages_moyen']:.1f} étages, "
                     f"{s['victoires_avec_un_mort']:.0%} des victoires avec un joueur mort"
                     + (f", {s['distance_moyenne']:.1f} cases entre les joueurs en moyenne" if s["distance_moyenne"] else "")
                     + " *(parties)*")
            for index in range(2):
                j = s["joueurs"][index]
                nom, idee = solo.nommer_build(j["recompenses_par_partie"])
                L.append(f"- {ROLES[index]} : **{nom}** ({idee[:-1]}) ; en combat il **{role_combat(j)}** "
                         f"({j['part_degats_subis']:.0%} des dégâts encaissés, {j['part_tues']:.0%} des monstres tués) ; "
                         f"plus gros dé en {de_prefere(j)}")
            L.append("")
    else:
        L.append(f"Parties non rejouées : {raison}\n")

    L.append("## 2. Progression de l'entraînement\n")
    L.append("![Fitness](fitness.png)\n")

    if resumes and etiquettes:
        L.append("## 3. Ce que fait chaque joueur *(parties)*\n")
        L.append("![Récompenses](recompenses_roles.png)\n")
        L.append("![Rôles](roles_combat.png)\n")
        L.append("| Couple | Rôle | Build | Dés | Encaisse | Visé | Tue | Morts / partie | Tours mort | Stats finales (mv/att/déf/port) |")
        L.append("| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |")
        for etiquette, s in zip(etiquettes, resumes):
            for index in range(2):
                j = s["joueurs"][index]
                f = j["stats_finales"]
                L.append(f"| {etiquette} | {ROLES[index]} | {solo.nommer_build(j['recompenses_par_partie'])[0]} | "
                         f"{de_prefere(j)} | {j['part_degats_subis']:.0%} | {j['part_vise']:.0%} | {j['part_tues']:.0%} | "
                         f"{j['morts']:.2f} | {j['tours_mort']:.1f} | "
                         f"{f['move']:.1f} / {f['attaque']:.1f} / {f['defense']:.1f} / {f['portee']:.1f} |")
        L.append(f"\n**Où meurent les joueurs** (morts par étage, sur {resumes[0]['nb_parties']} parties) :\n")
        for etiquette, s in zip(etiquettes, resumes):
            for index in range(2):
                morts = s["joueurs"][index]["etages_morts"]
                texte = ", ".join(f"étage {e} : {n}" for e, n in sorted(morts.items())) or "jamais"
                L.append(f"- {etiquette}, {ROLES[index].lower()} : {texte}")
        L.append("")

    L.append("## 4. Ce que les génomes privilégient *(poids)*\n")
    L.append("![Poids coopération](poids_cooperation.png)\n")
    for gen, analyse_sieges, coop in zip(gens, analyses, coops):
        L.append(f"### Génération {gen}\n")
        for index in range(2):
            a = analyse_sieges[index]
            L.append(f"**{ROLES[index]}** : build {solo.ordre_build_poids(a['build'])}")
            L += [f"- {p}" for p in solo.decrire_style(a["style"])]
            nets = [(POIDS_COOPERATION[n], v["moyenne"]) for n, v in coop[index].items()
                    if v["moyenne"] is not None and abs(v["moyenne"]) >= solo.SEUIL_STYLE and abs(v["moyenne"]) > (v["ecart"] or 0)]
            L.append("- Coopération (traits nets) : " + (", ".join(f"{n} {v:+.2f}" for n, v in nets) or "aucun"))
            L.append("")

    L.append("## 5. Limites\n")
    L.append(f"- Les poids « top » sont ceux des {solo.TOP_N} meilleurs couples du checkpoint.")
    L.append("- Les rôles (« encaisse », « tue ») sont lus avec des seuils de 60 % / 40 % : des choix de lecture.")
    L.append("- « Monstres qui le visent » : à chaque riposte, les monstres dont il est le joueur le plus proche.")
    if resumes:
        L.append(f"- {resumes[0]['nb_parties']} parties par couple : quelques points de victoires d'écart ne sont pas significatifs.")
    chemin = sortie / "rapport_strategie_duo.md"
    chemin.write_text("\n".join(L) + "\n", encoding="utf-8")
    return chemin


# --------------------------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("simulation", help="Dossier de la simulation duo")
    parser.add_argument("--parties", type=int, default=40, help="Parties rejouées par couple (défaut : 40)")
    parser.add_argument("--comparer", help="Dossier d'une autre sim duo : son couple record est rejoué sur les mêmes seeds")
    parser.add_argument("--sans-rejeu", action="store_true", help="N'analyse que les poids (rapide)")
    args = parser.parse_args()

    dossier = Path(args.simulation).resolve()
    checkpoints = solo.charger_checkpoints(dossier)
    if not checkpoints:
        raise SystemExit(f"Aucun checkpoint dans {dossier / 'checkpoints_population'}")
    if "joueurs" not in checkpoints[0]["individuals"][0]:
        raise SystemExit("Ce n'est pas une simulation duo : utiliser evolution_strategie.py.")
    record = solo.lire_json(dossier / "best_genome.json") if (dossier / "best_genome.json").exists() else None
    classe = checkpoints[-1].get("classe") or (record or {}).get("classe") or "PlayerBase"
    os.environ["OCD_CLASSE"] = classe
    gens = [c["generation"] for c in checkpoints]
    print(f"Simulation : {dossier.name} | classe : {classe} | checkpoints : {gens}")

    sortie = dossier / "evolution_strategie"
    sortie.mkdir(exist_ok=True)
    analyses = [[solo.analyser_poids(siege(c, numero)) for numero in range(2)] for c in checkpoints]
    coops = [poids_cooperation(c) for c in checkpoints]
    historique_path = dossier / "training_history.json"
    historique = solo.lire_json(historique_path) if historique_path.exists() else checkpoints[-1]["history"]
    solo.graphe_fitness(historique, gens, sortie / "fitness.png")
    graphe_cooperation(coops[-1], gens[-1], sortie / "poids_cooperation.png")

    etiquettes = resumes = raison = None
    if args.sans_rejeu:
        raison = "option `--sans-rejeu`."
    else:
        sys.path.insert(0, str(RACINE / "test_ia"))
        import convertor

        couples = {f"Gén. {c['generation']}": couple_record(c) for c in checkpoints}
        sources = [checkpoints[-1].get("features")]
        if record:
            couples[f"Record (gén. {record['generation']})"] = record["weights"]
            sources.append(record.get("features"))
        if args.comparer:
            autre = solo.lire_json(Path(args.comparer).resolve() / "best_genome.json")
            couples[f"{Path(args.comparer).name} (référence)"] = autre["weights"]
            sources.append(autre.get("features"))
        differentes = sorted({d for f in sources for d in convertor.features_differentes(f)})
        if differentes:
            raison = f"features différentes du code actuel ({', '.join(differentes)})."
        else:
            seeds = solo.lire_json(solo.FICHIER_SEEDS)[: args.parties]
            parties = rejouer(couples, seeds, classe)
            etiquettes = list(couples)
            resumes = [resumer(parties[e]) for e in etiquettes]
            graphe_recompenses_roles(etiquettes, resumes, sortie / "recompenses_roles.png")
            graphe_roles(etiquettes, resumes, sortie / "roles_combat.png")
            with open(sortie / "parties_rejouees_duo.json", "w", encoding="utf-8") as f:
                json.dump(parties, f, ensure_ascii=False, indent=1, default=str)
    if raison:
        print(f"Pas de rejeu : {raison}")
    rapport = ecrire_rapport(dossier, sortie, analyses, coops, gens, etiquettes, resumes, raison)
    print(f"Rapport : {rapport}")


if __name__ == "__main__":
    main()
