"""
Parties à deux bots (mode duo, OCD_MODE=duo) : uniquement IA contre les monstres, sans API ni réseau.

Les parties sont jouées en local (ou sur les workers SSH) avec ocd_lib : l'ordre des tours est celui du
serveur de jeu (CoopTurn), les décisions sont celles du bot du jeu (ocd_lib.ai), seul à calculer les
features duo. Le génome entraîné joue donc exactement comme il jouera dans l'application.

La fitness d'une seed est la moyenne de deux parties sur les cartes twoPlayer :
- self-play : les deux joueurs jouent le génome entraîné, avec la classe entraînée (« 2 IA ») ;
- mixte : le joueur 1 joue le génome solo du jeu de sa classe, tirée au hasard par seed (un partenaire
  qui ne se coordonne pas, à la place d'un humain), le joueur 2 joue le génome entraîné, comme le
  bot ajouté à une partie humaine dans l'application.
"""

import random
from collections.abc import Callable

import numpy as np
from convertor import FEATURES_GENOME, split_genome
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.FeatureConfig import FeatureConfig
from ocd_lib.ai.Genome import Genome
from ocd_lib.ai.TurnPlanner import REFUSED_ACTION
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.managers.CoopTurn import CoopTurn
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from ocd_lib.state.StateWin import StateWin

DOSSIER_CARTES_DUO = "ocd_lib/src/ocd_lib/loaders/difficultyLevel/twoPlayer"
GRILLES_DUO = {
    carte: GridLoader().load(f"{DOSSIER_CARTES_DUO}/DifficultyMap{carte}.json") for carte in ("Easy", "Medium", "Hard")
}
# Classes du partenaire de la partie mixte (le Paladin, sans skill, joue comme PlayerBase)
CLASSES_PARTENAIRE = ("PlayerBase", "Barbarian", "Witch", "Ranger")
# Le partenaire figé de la partie mixte : le génome solo du jeu pour sa classe
GENOMES_SOLO = {classe: Genome.for_player(classe) for classe in CLASSES_PARTENAIRE}


def genome_duo(w: np.ndarray) -> Genome:
    """Le génome du bot d'ocd_lib pour des poids de l'entraînement (réglages du convertor, duo compris)."""
    _, w_action, w_reward = split_genome(w)
    return Genome(
        tuple(float(x) for x in w_action),
        tuple(float(x) for x in w_reward),
        FeatureConfig.from_dict(FEATURES_GENOME),
    )


# Les deux parties d'une seed : chacune est une tâche à part, pour les jouer en parallèle.
PARTIES_DUO = ("self_play", "mixte")


def jouer_partie_duo(
    w: np.ndarray,
    seed: int,
    carte: str,
    partie: str,
    classe: str,
    max_tours_par_etage: int,
    fitness: Callable[..., float],
) -> float:
    """
    Une des deux parties d'une seed (PARTIES_DUO) ; la fitness de la seed est leur moyenne.
    fitness est compute_fitness (genetic_trainer), passée en paramètre pour éviter un import circulaire.
    """
    genome = genome_duo(w)
    if partie == "self_play":
        sieges = [(genome, classe), (genome, classe)]
    else:
        classe_partenaire = random.Random(seed).choice(CLASSES_PARTENAIRE)
        sieges = [(GENOMES_SOLO[classe_partenaire], classe_partenaire), (genome, classe)]
    return jouer_partie_bots(sieges, seed, carte, max_tours_par_etage, fitness)


def jouer_partie_bots(
    sieges: list[tuple[Genome, str]],
    seed: int,
    carte: str,
    max_tours_par_etage: int,
    fitness: Callable[..., float],
) -> float:
    """
    Une partie à plusieurs bots, chacun avec son génome et sa classe (dans l'ordre des joueurs).
    La fitness est celle de l'équipe : étages franchis ensemble, monstres tués et dégâts des deux
    joueurs, PV restants de l'équipe.
    """
    random.seed(seed)
    np.random.seed(seed)
    players = [PlayerFactory.create_default(classe) for _, classe in sieges]
    gm = GameManager(Board(GRILLES_DUO[carte], players, 0))
    tour = CoopTurn(gm)
    bots = [BotPlayer(genome, index) for index, (genome, _) in enumerate(sieges)]
    for index, bot in enumerate(bots):
        bot.planner.rng.seed(seed * 2 + index)  # relances simulées, séparées des dés de la partie

    etage_courant = 0
    tours_etage = 0
    tours_totaux = 0
    monstres_tues = 0
    degats_infliges = 0
    degats_subis = 0

    while not isinstance(gm.state, (StateWin, StateGameOver)):
        etage = gm.board.current_map_index or 0
        if etage != etage_courant:
            etage_courant, tours_etage = etage, 0
        if tours_etage > max_tours_par_etage:
            break
        state = gm.state

        if isinstance(state, StateMonster):
            tour.end_turn(0)
        elif isinstance(state, StateRollDice):
            tours_etage += 1
            tours_totaux += 1
            for index in tour.alive_players():
                tour.execute(RollDiceAction(index))
        elif isinstance(state, StateAssignDice):
            joueur = next(index for index in tour.alive_players() if tour.waits_for(index))
            actions = bots[joueur].choose_dice(gm)
            if not actions:
                raise RuntimeError("Le bot n'a trouvé aucune assignation des dés.")
            for action in actions:
                tour.execute(action)  # une relance arrive seule : les nouveaux dés sont choisis ensuite
        elif isinstance(state, StatePlayer):
            joueur = tour.active_player
            current_map = gm.board.current_map
            assert current_map is not None
            pv_avant = sum(max(0, m.hp) for m in current_map.monsters)
            vivants_avant = sum(1 for m in current_map.monsters if m.hp > 0)
            for action in bots[joueur].turn_plan(gm):
                try:
                    tour.execute(action)
                except REFUSED_ACTION:
                    break
            degats_infliges += max(0, pv_avant - sum(max(0, m.hp) for m in current_map.monsters))
            monstres_tues += max(0, vivants_avant - sum(1 for m in current_map.monsters if m.hp > 0))
            # Les monstres frappent à l'entrée dans StateMonster, après le dernier joueur
            pv_equipe = sum(max(0, p.hp) for p in gm.board.players)
            tour.end_turn(joueur)
            degats_subis += max(0, pv_equipe - sum(max(0, p.hp) for p in gm.board.players))
        elif isinstance(state, StateEndLvl):
            for index in range(len(players)):
                if tour.waits_for(index):
                    tour.execute(bots[index].choose_reward(gm) or RewardHpAction(index))

    gagne = isinstance(gm.state, StateWin)
    etage_atteint = gm.board.current_map_index or 0
    return fitness(
        levels_cleared=etage_atteint + 1 if gagne else etage_atteint,
        monsters_killed=monstres_tues,
        total_damage_dealt=degats_infliges,
        total_damage_taken=degats_subis,
        turns_played=tours_totaux,
        hp_remaining=sum(max(0, p.hp) for p in gm.board.players),
        max_hp=sum(p.max_hp for p in gm.board.players),
        won=gagne,
    )
