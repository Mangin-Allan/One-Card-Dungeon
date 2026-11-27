import copy
import json
import os
import random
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
    GENOME_SIZE,
    board_to_action_vector,
    board_to_dice_vector,
    precompute_dice_context,
    split_genome,
)
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.MoveAction import MoveAction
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

# Dijkstra et lignes de vue mis en cache, dans ce processus et dans les workers qui l'importent.
activer_caches()

# Une action refusée par le jeu : mauvais état (ArgumentError) ou action invalide (IActionError).
ACTION_REFUSEE = (ArgumentError, IActionError)

MAP_PATH = "ocd_lib/src/ocd_lib/loaders/difficultyLevel/onePlayer/DifficultyMapMedium.json"
BASE_GRIDS = GridLoader().load(MAP_PATH)

POPULATION_SIZE = 90
NB_GENERATIONS = 100
NB_PARTIES_EVAL = 15
# Sécurité de la simulation contre les parties sans fin (le vrai jeu n'a pas de limite) : assez
# large pour qu'une salle de 3 Orcs puisse être finie avec peu d'attaque.
MAX_TOURS_PAR_ETAGE = 50
# Rythme normal d'une partie, pour la fitness : au-delà, la pénalité de lenteur s'applique.
TOURS_ATTENDUS_PAR_ETAGE = 15
ELITE_COUNT = 3
RANDOM_IMMIGRANTS = 4
TOURNAMENT_K = 2
CROSSOVER_RATE = 0.8
MUTATION_RATE = 0.12
MUTATION_SIGMA = 0.16

# Les meilleurs de chaque génération sont rejoués jusqu'à ce nombre de parties : sur 15 parties,
# le bruit des dés (écart-type ~100) est plus grand que l'écart entre les bons individus.
NB_FINALISTES = 5
NB_PARTIES_FINALISTES = 60

# Choix des dés en planifiant le tour de chaque assignation (sinon : vecteur S_dices linéaire).
PLANIFIER_DES = True

# Paramètres du Beam Search pour la simulation d'un tour complet (StatePlayer)
BEAM_WIDTH = 5
MAX_ACTIONS_TOUR = 4


def creer_joueur_solo() -> AbcPlayer:
    return PlayerFactory.create_default(player_type="PlayerBase")


def creer_action_lancer_des(player_idx: int = 0) -> IAction:
    return RollDiceAction(player=player_idx)


def _copier_gm_rapide(gm: GameManager) -> GameManager:
    """Clonage ultra-rapide adapté aux modèles Pydantic à PrivateAttr (Board, Map, Entities)."""
    src_board = gm.board
    src_map = src_board.current_map

    # 1. Copie des joueurs via model_copy() (préserve leurs PrivateAttr)
    players_copy = [p.model_copy() for p in src_board._players]

    # 2. Copie légère de la Map courante (référence directe à _grid statique)
    map_copy: Map | None = None
    if src_map is not None:
        map_copy = Map.model_construct()
        map_copy._grid = src_map._grid
        map_copy._players = list(players_copy)  # Liste distincte de board_copy._players
        map_copy._monsters = [m.model_copy() for m in src_map._monsters]

    # 3. Copie légère du Board (référence directe aux 12 grilles _grids statiques)
    board_copy = Board.model_construct()
    board_copy._grids = src_board._grids
    board_copy._current_map = map_copy
    board_copy._current_map_index = src_board._current_map_index
    board_copy._players = players_copy

    # 4. Copie du GameManager et de son State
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

# Vecteurs S_action déjà calculés, par état du plateau (les 6 assignations des dés et le beam
# search retombent souvent sur les mêmes positions). Vidé quand il est plein.
TAILLE_MAX_MEMOIRE = 20_000
_vecteurs_action: dict[tuple[object, ...], np.ndarray] = {}
_vecteurs_riposte: dict[tuple[object, ...], np.ndarray | None] = {}


def _cle_plateau(board: Board) -> tuple[object, ...]:
    """Tout ce que lit board_to_action_vector et la riposte des monstres : l'étage, le joueur, les monstres."""
    p = board.players[0]
    current_map = board.current_map
    monstres = () if current_map is None else tuple((m.posx, m.posy, m.hp) for m in current_map.monsters)
    return (
        board.current_map_index,
        p.posx, p.posy, p.hp, p.max_hp,
        p.move, p.attack, p.defense, p.range,
        p.move_total, p.attack_total, p.defense_total, p.range_total,
        monstres,
    )


V = TypeVar("V")


def _memoriser(memoire: dict[tuple[object, ...], V], cle: tuple[object, ...], valeur: V) -> None:
    if len(memoire) >= TAILLE_MAX_MEMOIRE:
        memoire.clear()
    memoire[cle] = valeur


def vecteur_action(board: Board) -> np.ndarray:
    """board_to_action_vector, gardé en mémoire par état du plateau (le résultat ne dépend pas du génome)."""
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
    dice_context: dict[str, float | int] | None = None,
) -> float:
    """Évalue le plateau avec le sous-vecteur adapté à l'état courant."""
    if isinstance(gm.state, StateAssignDice):
        return float(np.dot(w_dices, board_to_dice_vector(gm.board, context=dice_context)))
    return float(np.dot(w_action, vecteur_action(gm.board)))

def choisir_meilleure_action(
    gm: GameManager,
    actions: list[IAction],
    w_dices: np.ndarray,
    w_action: np.ndarray,
) -> tuple[IAction | None, float]:
    """Choisit une action unique (utilisé pour StateAssignDice et StateEndLvl)."""
    meilleure_action = None
    meilleur_score = -float("inf")

    dice_context: dict[str, int|float] | None = None
    if isinstance(gm.state, StateAssignDice) and gm.board.players:
        player = gm.board.players[0]
        # Récupère la valeur max des dés lancés (dices peut contenir des objets Dice ou des int)
        raw_dices = getattr(player, "dices", [])
        max_die = max((getattr(d, "value", d) for d in raw_dices), default=6)
        dice_context = precompute_dice_context(gm.board, player.move + max_die)

    for action in actions:
        try:
            gm_sim = _copier_gm_rapide(gm)
            gm_sim.execute(action)
            score = evaluer_plateau(gm_sim, w_dices, w_action, dice_context=dice_context)
        except ACTION_REFUSEE:
            continue

        if score > meilleur_score:
            meilleur_score = score
            meilleure_action = action

    return meilleure_action, meilleur_score

def choisir_des_par_planification(
    gm: GameManager,
    actions: list[IAction],
    w_dices: np.ndarray,
    w_action: np.ndarray,
) -> tuple[IAction | None, list[IAction]]:
    """
    Choisit l'assignation des dés par ses conséquences : pour chacune (6 au plus), le tour est
    planifié (beam search), joué, puis évalué après la riposte des monstres. Une assignation qui
    vide la salle l'emporte, à PV restants égaux.

    Returns:
        L'assignation choisie, et le plan de son tour : il est joué tel quel ensuite, au lieu
        d'être planifié une deuxième fois (le beam search donne le même plan sur le même plateau).
    """
    meilleure_action: IAction | None = None
    meilleur_plan: list[IAction] = []
    meilleur_score = -float("inf")
    for action in actions:
        try:
            gm_sim = _copier_gm_rapide(gm)
            gm_sim.execute(action)
            gm_sim.next()  # StatePlayer
            plan = planifier_tour_complet(gm_sim, w_dices, w_action)
            for coup in plan:
                gm_sim.execute(coup)
        except ACTION_REFUSEE:
            continue
        current_map = gm_sim.board.current_map
        if current_map is not None and all(m.hp <= 0 for m in current_map.monsters):
            score = 1e6 + gm_sim.board.players[0].hp
        else:
            score = _evaluer_apres_riposte(gm_sim, w_dices, w_action)
        if score > meilleur_score:
            meilleur_score = score
            meilleure_action = action
            meilleur_plan = plan
    return meilleure_action, meilleur_plan


def generer_actions_etage(gm: GameManager, player_idx: int = 0) -> list[IAction]:
    current_map = gm.board.current_map
    if current_map is None or player_idx >= len(current_map.players):
        return []

    player = current_map.players[player_idx]
    state = gm.state
    actions: list[IAction] = []

    if isinstance(state, StateAssignDice):
        # Deux dés de même valeur donnent la même assignation : une seule est simulée.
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


def _evaluer_apres_riposte(gm: GameManager, w_dices: np.ndarray, w_action: np.ndarray) -> float:
    """
    Simule la transition vers StateMonster si des monstres sont encore vivants,
    afin d'évaluer l'état réel du joueur (PV restants et position des monstres) après leur riposte.
    """
    # La riposte ne dépend que du plateau (les monstres sont déterministes) : son résultat est
    # gardé en mémoire, None si le joueur meurt.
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
    beam_width: int = BEAM_WIDTH,
    max_steps: int = MAX_ACTIONS_TOUR,
) -> list[IAction]:
    """
    1. Explore les séquences d'actions par Beam Search rapide (score linéaire direct).
    2. Évalue la riposte réelle des monstres (_evaluer_apres_riposte) UNIQUEMENT
       sur les `beam_width` meilleures séquences finales (au lieu de 200+ branches).
    """
    etats_visites: set[tuple] = set()
    score_rapide_initial = evaluer_plateau(gm, w_dices, w_action)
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
                    m_next = gm_next.board.current_map.monsters
                    cle_etat = (
                        p_next.posx,
                        p_next.posy,
                        p_next.move_total,
                        p_next.attack_total,
                        tuple(m.hp for m in m_next),
                    )
                    if cle_etat in etats_visites:
                        continue
                    etats_visites.add(cle_etat)
                    score_rapide = evaluer_plateau(gm_next, w_dices, w_action)
                except ACTION_REFUSEE:
                    continue

                nouvelle_seq = seq_courante + [action]
                next_map = gm_next.board.current_map

                # Si la salle est nettoyée, cette séquence gagne immédiatement le tour
                if next_map is not None and all(m.hp <= 0 for m in next_map.monsters):
                    return nouvelle_seq

                candidats.append((score_rapide, gm_next, nouvelle_seq))

        if not candidats:
            break

        candidats.sort(key=lambda item: item[0], reverse=True)
        faisceau = candidats[:beam_width]
        meilleures_fins.extend(faisceau)

    # Garde uniquement les `beam_width + 1` meilleures séquences distinctes avant simulation de riposte
    meilleures_fins.sort(key=lambda item: item[0], reverse=True)
    finalistes = meilleures_fins[: beam_width + 1]

    meilleure_sequence: list[IAction] = []
    meilleur_score_riposte = -float("inf")

    for _, gm_fin, seq_fin in finalistes:
        score_riposte = _evaluer_apres_riposte(gm_fin, w_dices, w_action)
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
    # 1. Progression macro (moteur principal)
    score = levels_cleared * 200.0
    score += monsters_killed * 40.0
    if won:
        score += 1500.0

    # 2. Efficacité offensive et survie
    score += total_damage_dealt * 4.0
    score -= total_damage_taken * 3.0
    if levels_cleared > 0:
        score += (hp_remaining / max(1, max_hp)) * 50.0

    # 3. Anti-camping : pénalité croissante au-delà de TOURS_ATTENDUS_PAR_ETAGE tours par étage.
    # Une victoire demande ~11 à 12 tours par étage : à 6, la pénalité faisait préférer une
    # stratégie rapide qui gagne moins souvent. Au-delà de 15, elle punit fort l'IA qui traîne.
    expected_turns = (levels_cleared + 1) * TOURS_ATTENDUS_PAR_ETAGE
    overtime_turns = max(0, turns_played - expected_turns)
    score -= turns_played * 1.5
    score -= (overtime_turns ** 1.5) * 3.0

    return max(0.0, score)

def jouer_une_partie(w: np.ndarray, seed: int) -> float:
    random.seed(seed)
    np.random.seed(seed)

    w_dices, w_action = split_genome(w)
    player = creer_joueur_solo()
    board = Board(BASE_GRIDS, [player], 0)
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
            # Les monstres ont déjà frappé en entrant dans StateMonster (voir StatePlayer plus bas)
            gm.next()
            continue

        if isinstance(state, StateRollDice):
            tours_etage += 1
            tours_totaux += 1
            if 0 not in state.players_rolled_dice:
                gm.execute(creer_action_lancer_des(0))
            gm.next()
            continue

        if isinstance(state, (StateAssignDice, StateEndLvl)):
            actions = generer_actions_etage(gm)
            if actions:
                if PLANIFIER_DES and isinstance(state, StateAssignDice):
                    action, plan_du_tour = choisir_des_par_planification(gm, actions, w_dices, w_action)
                else:
                    action, _ = choisir_meilleure_action(gm, actions, w_dices, w_action)
                if action is not None:
                    gm.execute(action)
            gm.next()
            continue

        if isinstance(state, StatePlayer):
            plan_prevu, plan_du_tour = plan_du_tour, None  # servi à ce tour seulement
            current_map = gm.board.current_map
            if current_map is not None and not all(m.hp <= 0 for m in current_map.monsters):
                hp_monstres_avant = sum(max(0, m.hp) for m in current_map.monsters)
                vivants_avant = sum(1 for m in current_map.monsters if m.hp > 0)

                # Le plan trouvé en choisissant les dés est celui de ce plateau : pas de 2e planification
                if plan_prevu is not None:
                    sequence_actions = plan_prevu
                else:
                    sequence_actions = planifier_tour_complet(gm, w_dices, w_action)
                for action in sequence_actions:
                    gm.execute(action)

                hp_monstres_apres = sum(max(0, m.hp) for m in current_map.monsters)
                vivants_apres = sum(1 for m in current_map.monsters if m.hp > 0)

                degats_infliges_totaux += max(0, hp_monstres_avant - hp_monstres_apres)
                monstres_tues_totaux += max(0, vivants_avant - vivants_apres)
            # Ce next() crée StateMonster, dont l'entrée déplace les monstres et applique leurs
            # dégâts : c'est ici qu'ils se mesurent (les PV sous 0 ne comptent pas).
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


def jouer_partie_tache(args: tuple[np.ndarray, int]) -> float:
    """Une partie d'un génome sur une seed : la plus petite tâche envoyée aux processus."""
    w, seed = args
    return jouer_une_partie(w, seed)


def evaluer_individu(args: tuple[np.ndarray, list[int]]) -> float:
    w, seeds = args
    return float(np.mean([jouer_une_partie(w, seed) for seed in seeds]))


def evaluer_population(executor: Executor, population: list[np.ndarray], seeds: list[int]) -> list[float]:
    """
    Fitness de chaque génome : la moyenne de ses parties sur les seeds.

    Chaque partie (génome, seed) est une tâche à part : avec 15 génomes et 28 cœurs, les tâches
    par génome laissaient la moitié des cœurs sans travail.
    """
    taches = [(w, seed) for w in population for seed in seeds]
    if not taches:
        return []
    chunksize = max(1, len(taches) // ((os.cpu_count() or 1) * 4))
    scores = list(executor.map(jouer_partie_tache, taches, chunksize=chunksize))
    n = len(seeds)
    return [float(np.mean(scores[i * n:(i + 1) * n])) for i in range(len(population))]


def affiner_finalistes(
    evaluer: Callable[[list[np.ndarray], list[int]], list[float]],
    population: list[np.ndarray],
    fitnesses: list[float],
    rng_seeds: random.Random,
) -> list[float]:
    """
    Rejoue les NB_FINALISTES meilleurs sur des seeds de plus (communes à tous), pour que les élites
    et le record soient choisis sur NB_PARTIES_FINALISTES parties et non sur un coup de chance.
    Leur fitness devient la moyenne de toutes leurs parties.
    """
    extra = NB_PARTIES_FINALISTES - NB_PARTIES_EVAL
    if extra <= 0 or NB_FINALISTES <= 0:
        return fitnesses
    finalistes = sorted(range(len(population)), key=lambda i: fitnesses[i], reverse=True)[:NB_FINALISTES]
    seeds = [rng_seeds.randint(0, 10_000_000) for _ in range(extra)]
    scores = evaluer([population[i] for i in finalistes], seeds)
    affinees = list(fitnesses)
    for i, score in zip(finalistes, scores):
        affinees[i] = (fitnesses[i] * NB_PARTIES_EVAL + score * extra) / NB_PARTIES_FINALISTES
    return affinees


def normaliser(genome: np.ndarray) -> np.ndarray:
    """
    Divise le génome par son plus grand poids (en valeur absolue) : le plus fort vaut ±1.

    Le choix d'une action ne dépend que des proportions entre les poids (multiplier tous les poids
    par 2 ne change aucun choix). Normaliser garde ces proportions, là où couper à [-1, 1] bloquait
    les poids sur les bornes.
    """
    plus_grand = float(np.max(np.abs(genome)))
    if plus_grand == 0.0:
        return genome.astype(np.float32)
    return (genome / plus_grand).astype(np.float32)


def creer_population_initiale(taille_pop: int, taille_genome: int) -> list[np.ndarray]:
    return [
        normaliser(np.random.uniform(-1.0, 1.0, size=taille_genome))
        for _ in range(taille_pop)
    ]


def selection_tournoi(population: list[np.ndarray], fitnesses: list[float], k: int) -> np.ndarray:
    indices = random.sample(range(len(population)), k)
    meilleur_idx = max(indices, key=lambda idx: fitnesses[idx])
    return population[meilleur_idx]


def croisement_uniforme(p1: np.ndarray, p2: np.ndarray, taux: float) -> np.ndarray:
    if random.random() > taux:
        return p1.copy()
    masque = np.random.rand(len(p1)) < 0.5
    return np.where(masque, p1, p2).astype(np.float32)


def mutation_gaussienne(genome: np.ndarray, taux: float, sigma: float) -> np.ndarray:
    enfant = genome.copy()
    masque = np.random.rand(len(enfant)) < taux
    enfant[masque] += np.random.normal(0.0, sigma, size=int(np.sum(masque)))
    return normaliser(enfant)


def nouvelle_population(
    classement: list[tuple[float, np.ndarray]],
    population: list[np.ndarray],
    fitnesses: list[float],
    sigma: float,
) -> list[np.ndarray]:
    """La génération suivante : les élites, quelques immigrants aléatoires, puis les enfants."""
    suivante = [ind.copy() for _, ind in classement[:ELITE_COUNT]]
    suivante.extend(creer_population_initiale(RANDOM_IMMIGRANTS, GENOME_SIZE))
    while len(suivante) < POPULATION_SIZE:
        p1 = selection_tournoi(population, fitnesses, TOURNAMENT_K)
        p2 = selection_tournoi(population, fitnesses, TOURNAMENT_K)
        enfant = croisement_uniforme(p1, p2, CROSSOVER_RATE)
        suivante.append(mutation_gaussienne(enfant, MUTATION_RATE, sigma))
    return suivante


def ecrire_meilleur_genome(fichier: Path, gen: int, score: float, genome: np.ndarray) -> None:
    """Écrit le génome record et SA fitness (mesurée à la génération `gen`)."""
    w_dices, w_action = split_genome(genome)
    fichier.write_text(
        json.dumps(
            {
                "generation": gen,
                "fitness": score,
                "dice_vec_size": DICE_VEC_SIZE,
                "weights_dices": w_dices.tolist(),
                "weights_action": w_action.tolist(),
                "weights": genome.tolist(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def sigma_mutation(gens_sans_progres: int) -> float:
    """Plus d'exploration quand aucune génération n'a battu le record depuis 10 générations."""
    return 0.30 if gens_sans_progres >= 10 else MUTATION_SIGMA


def lancer_entrainement(fichier_sortie: str = "best_genome.json") -> np.ndarray:
    population = creer_population_initiale(POPULATION_SIZE, GENOME_SIZE)
    meilleur_global_w = population[0].copy()
    meilleur_global_score = -float("inf")
    gens_sans_progres = 0

    rng_seeds = random.Random(42)

    with ProcessPoolExecutor() as executor:
        for gen in range(1, NB_GENERATIONS + 1):
            seeds_fixes = [rng_seeds.randint(0, 10_000_000) for _ in range(NB_PARTIES_EVAL)]
            fitnesses = evaluer_population(executor, population, seeds_fixes)
            fitnesses = affiner_finalistes(
                lambda pop, seeds: evaluer_population(executor, pop, seeds), population, fitnesses, rng_seeds
            )

            classement = sorted(zip(fitnesses, population), key=lambda pair: pair[0], reverse=True)
            best_score_gen, best_w_gen = classement[0]
            mean_score_gen = float(np.mean(fitnesses))

            # Progrès = une génération bat le record (et non plus l'élite réévaluée sur d'autres seeds)
            if best_score_gen > meilleur_global_score:
                meilleur_global_score = best_score_gen
                meilleur_global_w = best_w_gen.copy()
                gens_sans_progres = 0
                ecrire_meilleur_genome(Path(fichier_sortie), gen, best_score_gen, meilleur_global_w)
            else:
                gens_sans_progres += 1

            print(
                f"Gen {gen:03d}/{NB_GENERATIONS} | "
                f"Max: {best_score_gen:7.2f} | "
                f"Moy: {mean_score_gen:7.2f} | "
                f"Record: {meilleur_global_score:7.2f}"
            )

            population = nouvelle_population(
                classement, population, fitnesses, sigma_mutation(gens_sans_progres)
            )

    return meilleur_global_w


if __name__ == "__main__":
    lancer_entrainement()