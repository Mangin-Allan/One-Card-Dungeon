"""
Parties à deux bots (mode duo, OCD_MODE=duo) : uniquement IA contre les monstres, sans API ni réseau.

Les parties sont jouées en local (ou sur les workers SSH) avec ocd_lib : l'ordre des tours est celui du
serveur de jeu (CoopTurn), les décisions sont celles du bot du jeu (ocd_lib.ai), seul à calculer les
features duo. Le génome entraîné joue donc exactement comme il jouera dans l'application.

Un individu est un couple : deux génomes, un par joueur, mis bout à bout. Deux copies d'un même génome
jouaient deux fois la même stratégie solo ; deux génomes différents se partagent les rôles : l'ouvreur
joue en premier à chaque tour, le finisseur après lui.
La fitness d'une seed est celle d'une partie du couple sur les cartes twoPlayer, avec la classe entraînée.
Les couples partent des meilleurs génomes d'une sim solo de la classe, mis dans le vecteur « cooperation »
(voir convertor.py et genetic_trainer.population_de_depart) : partis du hasard, ils n'apprenaient rien sur
le Medium duo (voir decisions_ia.md, section 8).
"""

import json
import random
from collections.abc import Callable
from pathlib import Path

import numpy as np
from convertor import FEATURES_GENOME, normalize_genome, split_genome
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
def genome_duo(w: np.ndarray) -> Genome:
    """Le génome du bot d'ocd_lib pour des poids de l'entraînement (réglages du convertor, duo compris)."""
    _, w_action, w_reward = split_genome(w)
    return Genome(
        tuple(float(x) for x in w_action),
        tuple(float(x) for x in w_reward),
        FeatureConfig.from_dict(FEATURES_GENOME),
    )


def _blocs_action(config: FeatureConfig) -> list[tuple[str, int]]:
    """Les blocs du vecteur d'action, dans l'ordre de BoardFeatures.action_vector."""
    blocs = [
        ("joueur", 9),
        ("level_progress", 1 if config.level_progress else 0),
        ("monstres", 9),
        ("menace_relative", 3 if config.relatives else 0),
        ("prochain_tour", 4 if config.next_turn else 0),
        ("skill", 1 if config.skill else 0),
        ("partenaire", FeatureConfig.DUO_ACTION_SIZE if config.duo else 0),
        ("cooperation", FeatureConfig.COOPERATION_ACTION_SIZE if config.cooperation else 0),
    ]
    return [(nom, taille) for nom, taille in blocs if taille]


def _blocs_recompense(config: FeatureConfig) -> list[tuple[str, int]]:
    """Les blocs du vecteur de récompense, dans l'ordre de BoardFeatures.reward_vector."""
    blocs = [
        ("bilan", 14),
        ("placement", 4 if config.placement else 0),
        ("percage", 1 if config.hardest_kill_time else 0),
        ("etages_restants", 1 if config.remaining_levels else 0),
        ("degats_restants", 1 if config.remaining_damage else 0),
        ("skill_portee", 1 if config.range_skill else 0),
        ("percage_equipe", 1 if config.duo else 0),
        ("cooperation", FeatureConfig.COOPERATION_REWARD_SIZE if config.cooperation else 0),
    ]
    return [(nom, taille) for nom, taille in blocs if taille]


def _recopier(poids: list[float], source: list[tuple[str, int]], cible: list[tuple[str, int]]) -> list[float]:
    """
    Les poids d'un vecteur source, rangés dans les blocs du vecteur cible. Un bloc absent de la source
    est à 0 : tirés au hasard, ses poids cassaient le génome (sims duo 013 et 014). Un bloc absent de la
    cible est retiré (level_progress, sans effet sur les choix).
    """
    par_bloc: dict[str, list[float]] = {}
    debut = 0
    for nom, taille in source:
        par_bloc[nom] = poids[debut : debut + taille]
        debut += taille
    if debut != len(poids):
        raise ValueError(f"{len(poids)} poids pour des blocs de {debut} poids.")
    resultat: list[float] = []
    for nom, taille in cible:
        resultat += list(par_bloc.get(nom, [0.0] * taille))
    return resultat


def genome_solo_vers_duo(action: list[float], recompense: list[float], config_solo: FeatureConfig) -> np.ndarray:
    """
    Un génome solo, de n'importe quelle version du vecteur, dans le vecteur coopération : ses poids gardent
    leur sens, les blocs qui lui manquent (coopération, et ceux ajoutés depuis) sont à 0. Le génome 013
    à deux sur le Medium : 3,8 étages et 4 victoires sur 40, contre 1,2 étage et aucune pour le 029, plus
    fort en solo (sa stratégie ne tient pas face aux monstres des cartes duo).
    """
    config_duo = FeatureConfig.from_dict(FEATURES_GENOME)
    return normalize_genome(np.array(
        _recopier(action, _blocs_action(config_solo), _blocs_action(config_duo))
        + _recopier(recompense, _blocs_recompense(config_solo), _blocs_recompense(config_duo)),
        dtype=np.float32,
    ))


def config_solo(donnees: dict, individu: dict, chemin: Path | None = None) -> FeatureConfig:
    """
    Les features d'un génome solo : celles enregistrées avec lui, sinon celles du best_genome.json de sa
    simulation (chemin : son fichier, les checkpoints des sims 020 et 022 n'ont pas leurs features et ont
    la même taille de vecteur avec des features différentes), sinon d'après la taille de ses vecteurs.
    """
    if donnees.get("features") is not None:
        return FeatureConfig.from_dict(donnees["features"])
    if chemin is not None:
        dossier = chemin.parent.parent if chemin.parent.name == "checkpoints_population" else chemin.parent
        record = dossier / "best_genome.json"
        if record.exists():
            features = json.loads(record.read_text(encoding="utf-8")).get("features")
            if features is not None:
                return FeatureConfig.from_dict(features)
    return FeatureConfig.from_sizes(
        len(individu.get("weights_dices", [])), len(individu["weights_action"]), len(individu["weights_reward"])
    )


def jouer_partie_couple(
    w: np.ndarray,
    seed: int,
    carte: str,
    classe: str,
    max_tours_par_etage: int,
    fitness: Callable[..., float],
) -> float:
    """
    Une partie du couple w (ses deux génomes bout à bout). Chaque génome a son rôle : le premier est
    l'ouvreur (joueur 1, il joue en premier à chaque tour), le second le finisseur (joueur 2, il joue
    après lui). fitness est compute_fitness (genetic_trainer), passée en paramètre pour éviter un
    import circulaire.
    """
    genomes = [genome_duo(membre) for membre in np.split(w, 2)]
    return jouer_partie_bots([(genome, classe) for genome in genomes], seed, carte, max_tours_par_etage, fitness)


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
