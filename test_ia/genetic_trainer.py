import copy
import json
import os
import random
import sys
from collections.abc import Callable
from concurrent.futures import Executor, ProcessPoolExecutor
from ctypes import ArgumentError
from itertools import permutations
from pathlib import Path
from typing import TypeVar

import numpy as np
from acceleration import activer_caches
from convertor import (
    DICE_VEC_SIZE,
    FEATURES_DUO,
    FEATURES_GENOME,
    GENOME_SIZE,
    PLANIFIER_DES,
    REWARD_VEC_SIZE,
    board_to_action_vector,
    board_to_dice_vector,
    board_to_reward_vector,
    features_differentes,
    normalize_genome,
    precompute_dice_context,
    split_genome,
)
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.player_actions.BarbarianAction import BarbarianAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.actions.player_actions.WitchAction import WitchAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from ocd_lib.state.StateWin import StateWin

# Dijkstra, lignes de vue et attributs Pydantic mis en cache dans ce processus et les workers.
activer_caches()

ACTION_REFUSEE = (ArgumentError, IActionError)

DOSSIER_CARTES = "ocd_lib/src/ocd_lib/loaders/difficultyLevel/onePlayer"
MAP_PATH = f"{DOSSIER_CARTES}/DifficultyMapMedium.json"
BASE_GRIDS = GridLoader().load(MAP_PATH)

# Cartes d'entraînement : chaque seed est jouée sur chaque carte, avec son poids. La fitness est le
# score brut (moyenne pondérée des cartes).
# Duo : le Medium depuis les génomes d'une sim solo de la classe (ou les couples d'une sim duo), donnés par
# OCD_DEPART_DUO (python test_ia/distributed_trainer_duo.py <Classe> --depart <fichier>), sinon l'Easy
# depuis des poids aléatoires. Sur le Medium, des couples partis du hasard meurent presque tous aux étages
# 1 et 2 : max 134 à la génération 1 (968 en solo) et ~370 à la génération 10 (sims duo 018 et 019). En
# Easy, la sim duo 022 gagne ~90 % des parties dès la génération 3, mais son couple record fait ~100 sur le
# Medium : un couple aléatoire gagne parfois en Easy, rien n'y oblige à apprendre la défense.
# OCD_CARTE_DUO (--carte <Easy|Medium|Hard>) impose la carte : depuis la carte duo Medium rééquilibrée, des
# couples aléatoires y sont relancés pour voir quelles stratégies émergent sans partir du solo.
DEPART_DUO = os.environ.get("OCD_DEPART_DUO") if FEATURES_DUO else None
CARTE_DUO = os.environ.get("OCD_CARTE_DUO") if FEATURES_DUO else None
CARTES_ENTRAINEMENT = (
    {CARTE_DUO: 1.0} if CARTE_DUO else {"Easy": 1.0} if FEATURES_DUO and DEPART_DUO is None else {"Medium": 1.0}
)
GRILLES = {carte: GridLoader().load(f"{DOSSIER_CARTES}/DifficultyMap{carte}.json") for carte in ("Easy", "Medium", "Hard")}

# Duo : un individu est un couple de deux génomes (duo.py), 80 couples joués 20 parties chacun, comme en solo (15 laissaient
# trop de place à la chance des dés pour départager des couples à ~15 % de victoires).
POPULATION_SIZE = 80 if FEATURES_DUO else 90
NB_GENERATIONS = 100
NB_PARTIES_EVAL = 20
NB_SEEDS_RENOUVELEES = 8
MAX_TOURS_PAR_ETAGE = 50
TOURS_ATTENDUS_PAR_ETAGE = 12
ELITE_COUNT = 3
# Pas d'immigrants en duo : un couple aléatoire ne gagne rien (sim duo 007 : 1 % de victoires), il prenait
# la place d'un enfant. La stagnation n'y garde que la mutation forte.
RANDOM_IMMIGRANTS = 0 if FEATURES_DUO else 6
TOURNAMENT_K = 2
CROSSOVER_RATE = 0.8
MUTATION_RATE = 0.15
# Duo : mutation deux fois plus douce. Les couples partent de génomes solo qui savent déjà jouer, une
# mutation à 0,14 coupait la fitness d'un enfant de moitié environ (sim duo 017, en solo comme en duo).
# Depuis des poids aléatoires, rien à préserver : la mutation du solo.
MUTATION_SIGMA = 0.07 if FEATURES_DUO and DEPART_DUO else 0.14

# Les meilleurs de chaque génération sont rejoués jusqu'à 60 parties pour filtrer le bruit des dés.
NB_FINALISTES = 5
NB_PARTIES_FINALISTES = 60

# Le record est jugé sur ces parties, les mêmes à chaque génération : sur des seeds qui changent,
# un tirage chanceux devenait un record imbattable, et le mode stagnation cassait la population.
NB_PARTIES_VALIDATION = 60
_rng_validation = random.Random(1234)
SEEDS_VALIDATION = [_rng_validation.randint(0, 10_000_000) for _ in range(NB_PARTIES_VALIDATION)]

# Avec 2000, une victoire (~9 650) valait à peine plus qu'une mort au dernier étage (~6 800) :
# sur 100 parties, simulation_009 gagnait 26 % contre 43 % pour simulation_007 à fitness égale.
BONUS_VICTOIRE = 5000.0

# Génomes d'un individu, mis bout à bout : un en solo, deux en duo (un par joueur).
JOUEURS_PAR_INDIVIDU = 2 if FEATURES_DUO else 1
TAILLE_INDIVIDU = GENOME_SIZE * JOUEURS_PAR_INDIVIDU

# Générations sans nouveau record avant une génération d'exploration forte (sigma et immigrants).
GENS_AVANT_STAGNATION = 8

# Classe jouée : un génome par classe, entraîné sur cette seule classe (pas de changement de classe
# en cours de partie). Choisie au lancement (OCD_CLASSE ou argument du script). Le Paladin, sans
# skill, joue comme PlayerBase.
CLASSES_BOT = {
    "PlayerBase": "PlayerBase",
    "Paladin": "PlayerBase",
    "Barbarian": "Barbarian",
    "Ranger": "Ranger",
    "Witch": "Witch",
}
# Tirages simulés pour estimer une relance des dés (Witch, Barbarian à 1 PV) : chacun planifie un tour
NB_TIRAGES_RELANCE = 4
# Hasard des tirages simulés, séparé de celui de la partie (semé avec la seed de la partie)
_rng_relance = random.Random()

# Paramètres du Beam Search pour la simulation d'un tour complet (StatePlayer)
BEAM_WIDTH = 8
FINALISTES_RIPOSTE = 12
MAX_ACTIONS_TOUR = 4


def classe_entrainement() -> str:
    """La classe jouée par le bot (OCD_CLASSE, PlayerBase par défaut), Paladin ramené à PlayerBase."""
    nom = os.environ.get("OCD_CLASSE", "PlayerBase")
    if nom not in CLASSES_BOT:
        raise ValueError(f"Classe inconnue : {nom!r} (au choix : {', '.join(CLASSES_BOT)}).")
    return CLASSES_BOT[nom]


def choisir_classe_lancement(argv: list[str]) -> str:
    """Lit la classe en argument du script (sinon OCD_CLASSE) ; l'environnement la transmet aux workers."""
    if len(argv) > 1:
        os.environ["OCD_CLASSE"] = argv[1]
    classe = classe_entrainement()
    os.environ["OCD_CLASSE"] = classe
    return classe


def semer_partie(seed: int) -> None:
    """Sème le hasard de la partie et celui des relances simulées."""
    random.seed(seed)
    np.random.seed(seed)
    _rng_relance.seed(seed)


def creer_joueur_solo(classe: str | None = None) -> AbcPlayer:
    return PlayerFactory.create_default(player_type=CLASSES_BOT[classe or classe_entrainement()])


def creer_action_lancer_des(player_idx: int = 0) -> IAction:
    return RollDiceAction(player=player_idx)


def _copier_gm_rapide(gm: GameManager) -> GameManager:
    """Clonage ultra-rapide adapté aux modèles Pydantic à PrivateAttr (Board, Map, Entities)."""
    src_board = gm.board
    src_map = src_board.current_map

    players_copy = [p.model_copy() for p in src_board._players]

    map_copy: Map | None = None
    if src_map is not None:
        map_copy = Map.model_construct()
        map_copy._grid = src_map._grid
        map_copy._players = list(players_copy)
        map_copy._monsters = [m.model_copy() for m in src_map._monsters]

    board_copy = Board.model_construct()
    board_copy._grids = src_board._grids
    board_copy._current_map = map_copy
    board_copy._current_map_index = src_board._current_map_index
    board_copy._players = players_copy

    gm_sim = GameManager.__new__(GameManager)
    gm_sim.board = board_copy
    gm_sim.saver = gm.saver
    gm_sim.player_manager = gm.player_manager
    gm_sim.monster_manager = gm.monster_manager
    gm_sim.state = copy.copy(gm.state)
    if hasattr(gm.state, "players_rolled_dice"):
        gm_sim.state.players_rolled_dice = list(gm.state.players_rolled_dice)
    if hasattr(gm.state, "rewarded_player"):
        gm_sim.state.rewarded_player = list(gm.state.rewarded_player)

    return gm_sim


TAILLE_MAX_MEMOIRE = 20_000
_vecteurs_action: dict[tuple[object, ...], np.ndarray] = {}
_vecteurs_riposte: dict[tuple[object, ...], np.ndarray | None] = {}

V = TypeVar("V")


def _cle_plateau(board: Board) -> tuple[object, ...]:
    """Clé complète des éléments lus par board_to_action_vector et la riposte."""
    p = board.players[0]
    current_map = board.current_map
    monstres = () if current_map is None else tuple((m.posx, m.posy, m.hp) for m in current_map.monsters)
    return (
        board.current_map_index,
        p.posx,
        p.posy,
        p.hp,
        p.max_hp,
        p.move,
        p.attack,
        p.defense,
        p.range,
        p.move_total,
        p.attack_total,
        p.defense_total,
        p.range_total,
        p.skill_available,
        monstres,
    )


def _memoriser(memoire: dict[tuple[object, ...], V], cle: tuple[object, ...], valeur: V) -> None:
    if len(memoire) >= TAILLE_MAX_MEMOIRE:
        memoire.clear()
    memoire[cle] = valeur


def vecteur_action(board: Board) -> np.ndarray:
    """board_to_action_vector mis en cache par état du plateau."""
    cle = _cle_plateau(board)
    vecteur = _vecteurs_action.get(cle)
    if vecteur is None:
        vecteur = board_to_action_vector(board)
        _memoriser(_vecteurs_action, cle, vecteur)
    return vecteur


def evaluer_plateau(
    gm: GameManager,
    w_dices: np.ndarray,
    w_action: np.ndarray,
    w_reward: np.ndarray,
    dice_context: dict[str, float | int] | None = None,
) -> float:
    """Évalue le plateau avec le sous-vecteur adapté à l'état courant."""
    if isinstance(gm.state, StateAssignDice):
        return float(np.dot(w_dices, board_to_dice_vector(gm.board, context=dice_context)))
    if isinstance(gm.state, StateEndLvl):
        return float(np.dot(w_reward, board_to_reward_vector(gm.board)))
    return float(np.dot(w_action, vecteur_action(gm.board)))


def choisir_meilleure_action(
    gm: GameManager,
    actions: list[IAction],
    w_dices: np.ndarray,
    w_action: np.ndarray,
    w_reward: np.ndarray,
) -> tuple[IAction | None, float]:
    """Choisit une action unique (utilisé pour StateEndLvl ou StateAssignDice sans planification)."""
    meilleure_action = None
    meilleur_score = -float("inf")

    dice_context: dict[str, int | float] | None = None
    if isinstance(gm.state, StateAssignDice) and gm.board.players:
        player = gm.board.players[0]
        raw_dices = getattr(player, "dices", [])
        max_die = max((getattr(d, "value", d) for d in raw_dices), default=6)
        dice_context = precompute_dice_context(gm.board, player.move + max_die)

    for action in actions:
        try:
            gm_sim = _copier_gm_rapide(gm)
            gm_sim.execute(action)
            score = evaluer_plateau(gm_sim, w_dices, w_action, w_reward, dice_context=dice_context)
        except ACTION_REFUSEE:
            continue

        if score > meilleur_score:
            meilleur_score = score
            meilleure_action = action

    return meilleure_action, meilleur_score


def _noter_phase_des(
    gm: GameManager,
    sequence: list[IAction],
    w_dices: np.ndarray,
    w_action: np.ndarray,
    w_reward: np.ndarray,
) -> tuple[float, list[IAction]] | None:
    """
    Joue une séquence de la phase des dés (skill éventuel puis assignation) sur une copie, planifie
    le tour qui suit et le note après la riposte des monstres (ou salle vidée). None si refusée.
    """
    try:
        gm_sim = _copier_gm_rapide(gm)
        for action in sequence:
            gm_sim.execute(action)
        gm_sim.next()  # StatePlayer
        plan = planifier_tour_complet(gm_sim, w_dices, w_action, w_reward)
        for coup in plan:
            gm_sim.execute(coup)
    except ACTION_REFUSEE:
        return None
    current_map = gm_sim.board.current_map
    if current_map is not None and all(m.hp <= 0 for m in current_map.monsters):
        return 1e6 + gm_sim.board.players[0].hp, plan
    return _evaluer_apres_riposte(gm_sim, w_action), plan


def _meilleure_phase_des(
    gm: GameManager,
    w_dices: np.ndarray,
    w_action: np.ndarray,
    w_reward: np.ndarray,
) -> tuple[float, list[IAction], list[IAction]]:
    """La meilleure séquence de la phase des dés avec les dés actuels : (note, séquence, plan du tour)."""
    meilleur: tuple[float, list[IAction], list[IAction]] = (-float("inf"), [], [])
    for sequence in options_phase_des(gm):
        resultat = _noter_phase_des(gm, sequence, w_dices, w_action, w_reward)
        if resultat is not None and resultat[0] > meilleur[0]:
            meilleur = (resultat[0], sequence, resultat[1])
    return meilleur


def options_phase_des(gm: GameManager, player_idx: int = 0) -> list[list[IAction]]:
    """
    Les séquences possibles de la phase des dés : chaque assignation, et pour un Ranger dont le skill
    est disponible, chaque dé mis en portée (le move n'a alors pas de dé) avec l'assignation des deux
    autres. La relance des dés (Witch, Barbarian) est à part : son résultat est aléatoire.
    """
    options: list[list[IAction]] = [[action] for action in generer_actions_etage(gm, player_idx)]
    current_map = gm.board.current_map
    if current_map is None or player_idx >= len(current_map.players):
        return options
    player = current_map.players[player_idx]
    if isinstance(player.skill(player_idx), RangerAction) and player.skill_available:
        dices = tuple(player.dices)
        vues: set[tuple[int, int, int]] = set()
        for portee_idx in range(3):
            autres = [i for i in range(3) if i != portee_idx]
            for a_idx, d_idx in permutations(autres):
                valeurs = (dices[portee_idx], dices[a_idx], dices[d_idx])
                if valeurs in vues:
                    continue
                vues.add(valeurs)
                options.append([
                    RangerAction(player_idx, portee_idx),
                    AssignDiceAction(player_idx, None, a_idx, d_idx),
                ])
    return options


def _relance_possible(gm: GameManager, player_idx: int = 0) -> IAction | None:
    """La relance des dés du joueur (Witch, ou Barbarian à 1 PV) si elle peut servir maintenant."""
    current_map = gm.board.current_map
    if current_map is None or player_idx >= len(current_map.players):
        return None
    player = current_map.players[player_idx]
    relance = player.skill(player_idx)
    if not isinstance(relance, (WitchAction, BarbarianAction)) or not player.skill_available:
        return None
    if isinstance(relance, BarbarianAction) and player.hp != 1:
        return None
    return relance


def choisir_des_par_planification(
    gm: GameManager,
    w_dices: np.ndarray,
    w_action: np.ndarray,
    w_reward: np.ndarray,
) -> tuple[list[IAction], list[IAction]]:
    """
    Simule le tour complet pour chaque séquence de la phase des dés (options_phase_des) et choisit
    celle dont l'issue après riposte des monstres (ou nettoyage immédiat de la salle) est la meilleure.
    Si la relance des dés est possible, sa valeur est estimée par Monte-Carlo : la moyenne des
    meilleurs tours sur NB_TIRAGES_RELANCE tirages simulés. Une relance renvoie un plan vide : les
    nouveaux dés sont choisis à l'appel suivant.

    Returns:
        tuple[list[IAction], list[IAction]]: Les actions de la phase des dés, et le plan du tour.
    """
    score, sequence, plan = _meilleure_phase_des(gm, w_dices, w_action, w_reward)
    relance = _relance_possible(gm)
    # Sans tirage : salle vidée avec ces dés (aucune relance ne fait mieux), ou mort assurée (aucune
    # ne fait pire). Le Barbarian à 1 PV, souvent dans ces cas, y passe plusieurs tours de suite.
    if relance is None or score >= 1e6:
        return sequence, plan
    if score <= -1e6:
        return [relance], []
    total = 0.0
    for _ in range(NB_TIRAGES_RELANCE):
        gm_sim = _copier_gm_rapide(gm)
        player = gm_sim.board.players[0]
        player.skill_available = False
        player.dices = (_rng_relance.randint(1, 6), _rng_relance.randint(1, 6), _rng_relance.randint(1, 6))
        total += _meilleure_phase_des(gm_sim, w_dices, w_action, w_reward)[0]
    if total / NB_TIRAGES_RELANCE > score:
        return [relance], []
    return sequence, plan


def generer_actions_etage(gm: GameManager, player_idx: int = 0) -> list[IAction]:
    current_map = gm.board.current_map
    if current_map is None or player_idx >= len(current_map.players):
        return []

    player = current_map.players[player_idx]
    state = gm.state
    actions: list[IAction] = []

    if isinstance(state, StateAssignDice):
        dices = tuple(player.dices)
        vues: set[tuple[int, int, int]] = set()
        for m_idx, a_idx, d_idx in permutations((0, 1, 2)):
            valeurs = (dices[m_idx], dices[a_idx], dices[d_idx])
            if valeurs in vues:
                continue
            vues.add(valeurs)
            actions.append(AssignDiceAction(player_idx, m_idx, a_idx, d_idx))

    elif isinstance(state, StatePlayer):
        reachable = VerifManager.reachable_tiles(player, current_map)
        px, py = player.posx, player.posy
        for (nx, ny), cost in reachable.items():
            if cost > 0 and (nx, ny) != (px, py):
                actions.append(MoveAction(player_idx, nx, ny))

        atk = player.attack_total
        for m_idx, monster in enumerate(current_map.monsters):
            if (
                monster.hp > 0
                and atk >= monster.defense
                and VerifManager.is_in_range(player, monster, current_map)
            ):
                actions.append(AttackAction(player_idx, m_idx))

    elif isinstance(state, StateEndLvl):
        if player.hp < player.max_hp:
            actions.append(RewardHpAction(player_idx))

        actions.extend([
            RewardStatAction(player_idx, move=1),
            RewardStatAction(player_idx, attack=1),
            RewardStatAction(player_idx, defense=1),
            RewardStatAction(player_idx, range=1),
        ])

    return actions


def _evaluer_apres_riposte(gm: GameManager, w_action: np.ndarray) -> float:
    """
    Simule la transition vers StateMonster si des monstres sont encore vivants,
    afin d'évaluer l'état réel du joueur (PV restants et position des monstres) après leur riposte.
    """
    cle = (type(gm.state), _cle_plateau(gm.board))
    if cle in _vecteurs_riposte:
        vecteur = _vecteurs_riposte[cle]
    else:
        gm_eval = _copier_gm_rapide(gm)
        if isinstance(gm_eval.state, StatePlayer):
            gm_eval.next()
        mort = (
            isinstance(gm_eval.state, StateGameOver)
            or not gm_eval.board.players
            or gm_eval.board.players[0].hp <= 0
        )
        vecteur = None if mort else vecteur_action(gm_eval.board)
        _memoriser(_vecteurs_riposte, cle, vecteur)
    if vecteur is None:
        return -1e6
    return float(np.dot(w_action, vecteur))


def planifier_tour_complet(
    gm: GameManager,
    w_dices: np.ndarray,
    w_action: np.ndarray,
    w_reward: np.ndarray,
    beam_width: int = BEAM_WIDTH,
    max_steps: int = MAX_ACTIONS_TOUR,
) -> list[IAction]:
    """
    1. Explore les séquences d'actions par Beam Search rapide (score linéaire direct).
    2. Évalue la riposte réelle des monstres (_evaluer_apres_riposte) sur les
       `FINALISTES_RIPOSTE` meilleures séquences finales.
    """
    etats_visites: set[tuple[object, ...]] = set()
    score_rapide_initial = evaluer_plateau(gm, w_dices, w_action, w_reward)
    faisceau: list[tuple[float, GameManager, list[IAction]]] = [
        (score_rapide_initial, gm, [])
    ]
    meilleures_fins: list[tuple[float, GameManager, list[IAction]]] = [
        (score_rapide_initial, gm, [])
    ]

    for _ in range(max_steps):
        candidats: list[tuple[float, GameManager, list[IAction]]] = []

        for _, gm_courant, seq_courante in faisceau:
            current_map = gm_courant.board.current_map
            if current_map is None or all(m.hp <= 0 for m in current_map.monsters):
                continue

            for action in generer_actions_etage(gm_courant):
                if seq_courante and isinstance(seq_courante[-1], MoveAction) and isinstance(action, MoveAction):
                    continue

                try:
                    gm_next = _copier_gm_rapide(gm_courant)
                    gm_next.execute(action)
                    p_next = gm_next.board.players[0]
                    assert gm_next.board.current_map is not None
                    m_next = gm_next.board.current_map.monsters
                    cle_etat: tuple[object, ...] = (
                        p_next.posx,
                        p_next.posy,
                        p_next.move_total,
                        p_next.attack_total,
                        tuple(m.hp for m in m_next),
                    )
                    if cle_etat in etats_visites:
                        continue
                    etats_visites.add(cle_etat)
                    score_rapide = evaluer_plateau(gm_next, w_dices, w_action, w_reward)
                except ACTION_REFUSEE:
                    continue

                nouvelle_seq = seq_courante + [action]
                next_map = gm_next.board.current_map

                if next_map is not None and all(m.hp <= 0 for m in next_map.monsters):
                    return nouvelle_seq

                candidats.append((score_rapide, gm_next, nouvelle_seq))

        if not candidats:
            break

        candidats.sort(key=lambda item: item[0], reverse=True)
        faisceau = candidats[:beam_width]
        meilleures_fins.extend(faisceau)

    meilleures_fins.sort(key=lambda item: item[0], reverse=True)
    finalistes = meilleures_fins[:FINALISTES_RIPOSTE]

    meilleure_sequence: list[IAction] = []
    meilleur_score_riposte = -float("inf")

    for _, gm_fin, seq_fin in finalistes:
        score_riposte = _evaluer_apres_riposte(gm_fin, w_action)
        if score_riposte > meilleur_score_riposte:
            meilleur_score_riposte = score_riposte
            meilleure_sequence = seq_fin

    return meilleure_sequence


def compute_fitness(
    levels_cleared: int,
    monsters_killed: int,
    total_damage_dealt: int,
    total_damage_taken: int,
    turns_played: int,
    hp_remaining: int,
    max_hp: int,
    won: bool,
) -> float:
    # 1. Progression macro convexe (valorise fortement les étages 7 à 12)
    score = (levels_cleared ** 1.5) * 150.0
    score += monsters_killed * 40.0
    if won:
        score += BONUS_VICTOIRE

    # 2. Efficacité offensive et survie
    score += total_damage_dealt * 4.0
    score -= total_damage_taken * 3.0
    if levels_cleared > 0:
        score += (hp_remaining / max(1, max_hp)) * 60.0

    # 3. Anti-camping modéré (12 tours/étage) pour ne pas pénaliser le kiting sur les salles difficiles
    expected_turns = (levels_cleared + 1) * TOURS_ATTENDUS_PAR_ETAGE
    overtime_turns = max(0, turns_played - expected_turns)
    score -= turns_played * 1.0
    score -= (overtime_turns ** 1.5) * 3.0

    return max(0.0, score)


def jouer_une_partie(w: np.ndarray, seed: int, carte: str = "Medium") -> float:
    semer_partie(seed)

    w_dices, w_action, w_reward = split_genome(w)
    player = creer_joueur_solo()
    board = Board(GRILLES[carte], [player], 0)
    gm = GameManager(board)

    etage_courant = 0
    tours_etage = 0
    tours_totaux = 0
    monstres_tues_totaux = 0
    degats_infliges_totaux = 0
    degats_subis_totaux = 0
    plan_du_tour: list[IAction] | None = None

    while True:
        state = gm.state

        if isinstance(state, (StateWin, StateGameOver)):
            break

        idx_map = gm.board.current_map_index or 0
        if idx_map != etage_courant:
            etage_courant = idx_map
            tours_etage = 0

        if tours_etage > MAX_TOURS_PAR_ETAGE:
            break

        if isinstance(state, StateMonster):
            gm.next()
            continue

        if isinstance(state, StateRollDice):
            tours_etage += 1
            tours_totaux += 1
            if 0 not in state.players_rolled_dice:
                gm.execute(creer_action_lancer_des(0))
            gm.next()
            continue

        if PLANIFIER_DES and isinstance(state, StateAssignDice):
            phase_des, plan_du_tour = choisir_des_par_planification(gm, w_dices, w_action, w_reward)
            for action in phase_des:
                gm.execute(action)
            # Après une relance, les nouveaux dés sont choisis au passage suivant
            if not (phase_des and isinstance(phase_des[-1], (WitchAction, BarbarianAction))):
                gm.next()
            continue

        if isinstance(state, (StateAssignDice, StateEndLvl)):
            actions = generer_actions_etage(gm)
            if actions:
                action, _ = choisir_meilleure_action(gm, actions, w_dices, w_action, w_reward)
                if action is not None:
                    gm.execute(action)
            gm.next()
            continue

        if isinstance(state, StatePlayer):
            plan_prevu, plan_du_tour = plan_du_tour, None
            current_map = gm.board.current_map
            if current_map is not None and not all(m.hp <= 0 for m in current_map.monsters):
                hp_monstres_avant = sum(max(0, m.hp) for m in current_map.monsters)
                vivants_avant = sum(1 for m in current_map.monsters if m.hp > 0)

                if plan_prevu is not None:
                    sequence_actions = plan_prevu
                else:
                    sequence_actions = planifier_tour_complet(gm, w_dices, w_action, w_reward)
                for action in sequence_actions:
                    gm.execute(action)

                hp_monstres_apres = sum(max(0, m.hp) for m in current_map.monsters)
                vivants_apres = sum(1 for m in current_map.monsters if m.hp > 0)

                degats_infliges_totaux += max(0, hp_monstres_avant - hp_monstres_apres)
                monstres_tues_totaux += max(0, vivants_avant - vivants_apres)

            # Les monstres frappent dès l'entrée dans StateMonster (déclenchée par ce next()).
            hp_avant = max(0, player.hp)
            gm.next()
            degats_subis_totaux += max(0, hp_avant - max(0, player.hp))
            continue

    a_gagne = isinstance(gm.state, StateWin)
    etage_atteint = gm.board.current_map_index or 0
    levels_cleared = (etage_atteint + 1) if a_gagne else etage_atteint

    return compute_fitness(
        levels_cleared=levels_cleared,
        monsters_killed=monstres_tues_totaux,
        total_damage_dealt=degats_infliges_totaux,
        total_damage_taken=degats_subis_totaux,
        turns_played=tours_totaux,
        hp_remaining=max(0, player.hp),
        max_hp=player.max_hp,
        won=a_gagne,
    )


def jouer_partie_tache(args: tuple[np.ndarray, int, str, str]) -> float:
    """
    Une partie d'un individu sur une seed et une carte : unité de travail parallèle optimale.
    En mode duo (OCD_MODE=duo), la partie du couple (voir duo.py).
    """
    w, seed, carte, _ = args
    if FEATURES_DUO:
        from duo import jouer_partie_couple

        return jouer_partie_couple(w, seed, carte, classe_entrainement(), MAX_TOURS_PAR_ETAGE, compute_fitness)
    return jouer_une_partie(w, seed, carte)


def parties_par_seed() -> tuple[str, ...]:
    """Les parties jouées sur chaque seed (moyennées) : une, en solo comme en duo."""
    return ("duo",) if FEATURES_DUO else ("solo",)




def evaluer_population(
    executor: Executor,
    population: list[np.ndarray],
    seeds: list[int],
    cartes: dict[str, float] | None = None,
) -> list[float]:
    """
    Fitness de chaque génome : sur chaque carte, la moyenne de ses parties, puis la moyenne
    pondérée des cartes (CARTES_ENTRAINEMENT par défaut).
    Chaque partie (génome, carte, seed, et en duo self-play ou mixte) est une tâche, pour exploiter tous les cœurs.
    """
    cartes = CARTES_ENTRAINEMENT if cartes is None else cartes
    parties = parties_par_seed()
    taches = [(w, seed, carte, partie) for w in population for carte in cartes for seed in seeds for partie in parties]
    if not taches:
        return []
    chunksize = max(1, len(taches) // ((os.cpu_count() or 1) * 4))
    scores = list(executor.map(jouer_partie_tache, taches, chunksize=chunksize))
    n, poids = len(seeds) * len(parties), list(cartes.values())
    par_genome = len(cartes) * n
    fitnesses = []
    for i in range(len(population)):
        bloc = scores[i * par_genome : (i + 1) * par_genome]
        par_carte = [float(np.mean(bloc[j * n : (j + 1) * n])) for j in range(len(cartes))]
        fitnesses.append(float(np.average(par_carte, weights=poids)))
    return fitnesses


def evaluer_paires(
    executor: Executor,
    population: list[np.ndarray],
    paires: list[tuple[int, int]],
    cartes: dict[str, float] | None = None,
) -> list[float]:
    """
    Score de chaque paire (indice du génome, seed) : sur chaque carte la moyenne de ses parties, puis la
    moyenne pondérée des cartes. La fitness d'un génome (evaluer_population) est la moyenne de ses paires :
    les paires d'un génome peuvent donc être jouées sur des machines différentes.
    """
    cartes = CARTES_ENTRAINEMENT if cartes is None else cartes
    parties = parties_par_seed()
    taches = [(population[i], seed, carte, partie) for i, seed in paires for carte in cartes for partie in parties]
    if not taches:
        return []
    chunksize = max(1, len(taches) // ((os.cpu_count() or 1) * 4))
    scores = list(executor.map(jouer_partie_tache, taches, chunksize=chunksize))
    n, poids = len(parties), list(cartes.values())
    par_paire = len(cartes) * n
    resultats = []
    for k in range(len(paires)):
        bloc = scores[k * par_paire : (k + 1) * par_paire]
        par_carte = [float(np.mean(bloc[j * n : (j + 1) * n])) for j in range(len(cartes))]
        resultats.append(float(np.average(par_carte, weights=poids)))
    return resultats


def valider_genomes(
    evaluer: Callable[[list[np.ndarray], list[int], dict[str, float]], list[float]], genomes: list[np.ndarray]
) -> list[tuple[float, dict[str, float]]]:
    """Score de validation de chaque génome (SEEDS_VALIDATION) sur chaque carte, et leur moyenne pondérée."""
    scores = {carte: evaluer(genomes, SEEDS_VALIDATION, {carte: 1.0}) for carte in CARTES_ENTRAINEMENT}
    poids = list(CARTES_ENTRAINEMENT.values())
    resultats = []
    for k in range(len(genomes)):
        par_carte = {carte: scores_carte[k] for carte, scores_carte in scores.items()}
        resultats.append((float(np.average(list(par_carte.values()), weights=poids)), par_carte))
    return resultats


def valider_par_carte(
    evaluer: Callable[[list[np.ndarray], list[int], dict[str, float]], list[float]], genome: np.ndarray
) -> tuple[float, dict[str, float]]:
    """Score de validation du génome (SEEDS_VALIDATION) sur chaque carte, et leur moyenne pondérée."""
    return valider_genomes(evaluer, [genome])[0]


def choisir_finalistes(fitnesses: list[float]) -> list[int]:
    """Les indices des NB_FINALISTES meilleurs génomes, rejoués par affiner_finalistes."""
    return sorted(range(len(fitnesses)), key=lambda i: fitnesses[i], reverse=True)[:NB_FINALISTES]


def affiner_finalistes(
    evaluer: Callable[[list[np.ndarray], list[int]], list[float]],
    population: list[np.ndarray],
    fitnesses: list[float],
    rng_seeds: random.Random,
) -> list[float]:
    """
    Rejoue les NB_FINALISTES meilleurs jusqu'à NB_PARTIES_FINALISTES parties afin de choisir
    les élites et le champion sur une estimation à faible variance.
    """
    extra = NB_PARTIES_FINALISTES - NB_PARTIES_EVAL
    if extra <= 0 or NB_FINALISTES <= 0:
        return fitnesses
    finalistes = choisir_finalistes(fitnesses)
    seeds = [rng_seeds.randint(0, 10_000_000) for _ in range(extra)]
    scores = evaluer([population[i] for i in finalistes], seeds)
    affinees = list(fitnesses)
    for i, score in zip(finalistes, scores):
        affinees[i] = (fitnesses[i] * NB_PARTIES_EVAL + score * extra) / NB_PARTIES_FINALISTES
    return affinees


def membres(individu: np.ndarray) -> list[np.ndarray]:
    """Les génomes d'un individu : lui-même en solo, les deux joueurs du couple en duo."""
    return np.split(individu, JOUEURS_PAR_INDIVIDU)


def normaliser_individu(individu: np.ndarray) -> np.ndarray:
    """Normalisation L2 de chaque génome de l'individu (chaque joueur garde sa propre échelle)."""
    return np.concatenate([normalize_genome(genome) for genome in membres(individu)])


def creer_population_initiale(taille_pop: int) -> list[np.ndarray]:
    return [
        normaliser_individu(np.random.uniform(-1.0, 1.0, size=TAILLE_INDIVIDU).astype(np.float32))
        for _ in range(taille_pop)
    ]


# Départ du duo depuis une sim solo : les meilleurs génomes, en couples ordonnés (ouvreur, finisseur)
# tirés au hasard parmi eux, sans couple en double. Leurs poids coopération sont à 0 : ils jouent d'abord
# comme en solo (génome Ranger 028 à deux : 4 étages et 6 victoires sur 40 en Medium).
NB_GENOMES_SOLO_DEPART = 20


def population_de_depart() -> list[np.ndarray]:
    """
    La première génération : des poids aléatoires, ou en duo (DEPART_DUO) les couples formés avec les
    génomes d'un checkpoint de population solo, ou ceux d'une sim duo (checkpoint de population, ou le
    couple record de best_genome.json et des mutants).
    """
    if DEPART_DUO is None:
        return creer_population_initiale(POPULATION_SIZE)
    donnees = json.loads(Path(DEPART_DUO).read_text(encoding="utf-8"))
    individus = sorted(donnees.get("individuals", [donnees]), key=lambda individu: individu.get("rank", 0))
    if "joueurs" not in individus[0]:
        return couples_depuis_solo(donnees, individus)
    differences = features_differentes(donnees.get("features"))
    if differences:
        raise ValueError(f"{DEPART_DUO} : features différentes du code actuel ({', '.join(differences)}).")
    couples = [
        np.concatenate([
            np.array(j.get("weights_dices", []) + j["weights_action"] + j["weights_reward"], dtype=np.float32)
            for j in individu["joueurs"]
        ])
        for individu in individus[:POPULATION_SIZE]
    ]
    if any(len(couple) != TAILLE_INDIVIDU for couple in couples):
        raise ValueError(f"{DEPART_DUO} : des couples n'ont pas {TAILLE_INDIVIDU} poids.")
    repris = len(couples)
    while len(couples) < POPULATION_SIZE:
        couples.append(mutation_gaussienne(couples[len(couples) % repris], MUTATION_RATE, MUTATION_SIGMA))
    print(f"Départ : {repris} couples repris de {DEPART_DUO}, {POPULATION_SIZE - repris} mutants")
    return couples


def couples_depuis_solo(donnees: dict, individus: list[dict]) -> list[np.ndarray]:
    """
    Les couples de départ formés avec les NB_GENOMES_SOLO_DEPART meilleurs génomes d'une sim solo, de
    n'importe quelle version du vecteur : chacun est mis dans le vecteur coopération (duo.genome_solo_vers_duo,
    blocs absents à 0), puis POPULATION_SIZE couples ordonnés différents sont tirés parmi eux.
    """
    from duo import config_solo, genome_solo_vers_duo

    config = config_solo(donnees, individus[0], Path(DEPART_DUO) if DEPART_DUO else None)
    genomes = [
        genome_solo_vers_duo(individu["weights_action"], individu["weights_reward"], config)
        for individu in individus[:NB_GENOMES_SOLO_DEPART]
    ]
    paires = random.sample(list(permutations(range(len(genomes)), 2)), POPULATION_SIZE)
    print(f"Départ : {POPULATION_SIZE} couples formés avec les {len(genomes)} meilleurs génomes de {DEPART_DUO}")
    return [normaliser_individu(np.concatenate([genomes[i], genomes[j]])) for i, j in paires]


def selection_tournoi(population: list[np.ndarray], fitnesses: list[float], k: int) -> np.ndarray:
    indices = random.sample(range(len(population)), k)
    meilleur_idx = max(indices, key=lambda idx: fitnesses[idx])
    return population[meilleur_idx]


def croisement_blx_alpha(
    p1: np.ndarray, p2: np.ndarray, taux: float, alpha: float = 0.35
) -> np.ndarray:
    """
    Croisement continu BLX-alpha préservant les corrélations et explorant autour des parents.
    En duo, chaque joueur de l'enfant est croisé avec le joueur du même rôle de l'autre couple (ouvreur
    avec ouvreur, finisseur avec finisseur) : chacun a sa propre stratégie.
    """
    if random.random() > taux:
        return p1.copy()
    enfant = []
    for g1, g2 in zip(membres(p1), membres(p2)):
        lo = np.minimum(g1, g2)
        hi = np.maximum(g1, g2)
        diff = hi - lo
        enfant.append(np.random.uniform(lo - alpha * diff, hi + alpha * diff).astype(np.float32))
    return normaliser_individu(np.concatenate(enfant))


def mutation_gaussienne(genome: np.ndarray, taux: float, sigma: float) -> np.ndarray:
    enfant = genome.copy()
    masque = np.random.rand(len(enfant)) < taux
    if np.any(masque):
        enfant[masque] += np.random.normal(0.0, sigma, size=int(np.sum(masque)))
    return normaliser_individu(enfant)


def sigma_mutation(gens_sans_progres: int) -> float:
    return 2 * MUTATION_SIGMA if gens_sans_progres >= GENS_AVANT_STAGNATION else MUTATION_SIGMA


def nouvelle_population(
    classement: list[tuple[float, np.ndarray]],
    population: list[np.ndarray],
    fitnesses: list[float],
    gens_sans_progres: int,
    record: np.ndarray | None = None,
) -> list[np.ndarray]:
    """
    Génération suivante avec élitisme, immigrants anti-stagnation, BLX-alpha et normalisation L2.
    Le génome record (meilleure validation) est réinjecté tel quel avec les élites : les élites sont
    les meilleurs à l'entraînement, sur des seeds qui changent, et le record pouvait sortir du top
    puis disparaître de la population (sim 021 : validation du meilleur en baisse après le record).
    """
    stagnation = gens_sans_progres >= GENS_AVANT_STAGNATION
    sigma_courant = sigma_mutation(gens_sans_progres)
    nb_immigrants = POPULATION_SIZE // 4 if stagnation and RANDOM_IMMIGRANTS else RANDOM_IMMIGRANTS

    suivante = [ind.copy() for _, ind in classement[:ELITE_COUNT]]
    if record is not None and not any(np.array_equal(record, ind) for ind in suivante):
        suivante.append(record.copy())
    suivante.extend(creer_population_initiale(nb_immigrants))
    while len(suivante) < POPULATION_SIZE:
        p1 = selection_tournoi(population, fitnesses, TOURNAMENT_K)
        p2 = selection_tournoi(population, fitnesses, TOURNAMENT_K)
        enfant = croisement_blx_alpha(p1, p2, CROSSOVER_RATE)
        suivante.append(mutation_gaussienne(enfant, MUTATION_RATE, sigma_courant))
    return suivante


def texte_cartes(par_carte: dict[str, float]) -> str:
    """Le score de chaque carte, pour le journal (ex. "Medium 7186 | Hard 392")."""
    return " | ".join(f"{carte} {score:.0f}" for carte, score in par_carte.items())


def poids_individu(individu: np.ndarray) -> dict[str, object]:
    """
    Les poids d'un individu pour les fichiers JSON : ceux du génome en solo, ceux de chaque joueur du
    couple en duo ("joueurs").
    """
    par_genome = []
    for genome in membres(individu):
        w_dices, w_action, w_reward = split_genome(genome)
        par_genome.append({
            "weights_dices": w_dices.tolist(),
            "weights_action": w_action.tolist(),
            "weights_reward": w_reward.tolist(),
        })
    if FEATURES_DUO:
        return {"joueurs": par_genome, "weights": individu.tolist()}
    return {**par_genome[0], "weights": individu.tolist()}


def ecrire_meilleur_genome(fichier: Path, gen: int, score: float, genome: np.ndarray) -> None:
    """Écrit l'individu record (génome, ou couple en duo) et sa fitness sur les seeds de validation."""
    fichier.write_text(
        json.dumps(
            {
                "generation": gen,
                "fitness": score,
                "classe": classe_entrainement(),
                "mode": "duo" if FEATURES_DUO else "solo",
                "dice_vec_size": DICE_VEC_SIZE,
                "features": FEATURES_GENOME,
                "cartes": CARTES_ENTRAINEMENT,
                "reward_vec_size": REWARD_VEC_SIZE,
                **poids_individu(genome),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def lancer_entrainement(fichier_sortie: str = "best_genome.json") -> np.ndarray:
    population = population_de_depart()
    meilleur_global_w = population[0].copy()
    meilleur_global_score = -float("inf")
    gens_sans_progres = 0

    rng_seeds = random.Random(42)
    seeds_fixes = [rng_seeds.randint(0, 10_000_000) for _ in range(NB_PARTIES_EVAL)]

    with ProcessPoolExecutor() as executor:
        def evaluer_lot(lot: list[np.ndarray], seeds: list[int], cartes: dict[str, float] | None = None) -> list[float]:
            return evaluer_population(executor, lot, seeds, cartes)

        for gen in range(1, NB_GENERATIONS + 1):
            if gen > 1:
                seeds_fixes = seeds_fixes[NB_SEEDS_RENOUVELEES:] + [
                    rng_seeds.randint(0, 10_000_000) for _ in range(NB_SEEDS_RENOUVELEES)
                ]

            fitnesses = evaluer_lot(population, seeds_fixes)
            fitnesses = affiner_finalistes(evaluer_lot, population, fitnesses, rng_seeds)

            classement = sorted(
                zip(fitnesses, population),
                key=lambda pair: pair[0],
                reverse=True,
            )
            best_score_gen, best_w_gen = classement[0]
            mean_score_gen = float(np.mean(fitnesses))
            score_validation, validation_cartes = valider_par_carte(evaluer_lot, best_w_gen)

            if score_validation > meilleur_global_score:
                meilleur_global_score = score_validation
                meilleur_global_w = best_w_gen.copy()
                gens_sans_progres = 0
                ecrire_meilleur_genome(Path(fichier_sortie), gen, score_validation, meilleur_global_w)
            else:
                gens_sans_progres += 1

            print(
                f"Gen {gen:03d}/{NB_GENERATIONS} | "
                f"Max: {best_score_gen:5.2f} | "
                f"Moy: {mean_score_gen:5.2f} | "
                f"Valid: {score_validation:5.2f} ({texte_cartes(validation_cartes)}) | "
                f"Record: {meilleur_global_score:5.2f}"
            )

            population = nouvelle_population(
                classement, population, fitnesses, gens_sans_progres, meilleur_global_w
            )
            if gens_sans_progres >= GENS_AVANT_STAGNATION:
                gens_sans_progres = 0  # une seule génération d'exploration forte, pas jusqu'au record

    return meilleur_global_w


if __name__ == "__main__":
    print(f"Classe entraînée : {choisir_classe_lancement(sys.argv)} ({'duo' if FEATURES_DUO else 'solo'})")
    lancer_entrainement()
