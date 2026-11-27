"""
Conversion d'un plateau en vecteurs de features, évalués par le génome (score = poids · features).

Le score est linéaire : l'IA choisit l'action dont le plateau obtenu a le meilleur score. Une
feature qui a la même valeur pour toutes les actions candidates s'annule donc dans le choix.
Les features d'interaction (ex. « PV bas x défense ») et les features qui comparent les stats du
joueur à celles du monstre permettent au génome d'adapter ses choix au contexte.

Deux vecteurs :
- S_dices (DICE_VEC_SIZE) : pendant StateAssignDice, pour choisir l'assignation des dés ;
- S_action (ACTION_VEC_SIZE) : pendant StatePlayer (beam search) et StateEndLvl (récompense).
"""

import numpy as np
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.models.entities.Monster import Monster

MAX_MONSTERS = 4
MONSTER_SLOT_SIZE = 6
PLAYER_BLOCK_SIZE = 20
DICE_VEC_SIZE = 17
ACTION_VEC_SIZE = PLAYER_BLOCK_SIZE + MAX_MONSTERS * MONSTER_SLOT_SIZE  # 44
GENOME_SIZE = DICE_VEC_SIZE + ACTION_VEC_SIZE  # 61

# Distance au-delà de laquelle les features de distance valent 1 (cartes 5x5 : ~12 au plus).
DISTANCE_MAX = 15.0
# PV maximum d'un monstre (Orc et Démon) : les PV restants sont des coups à donner (1 PV par coup).
MONSTER_HP_MAX = 5.0
# « Tours pour vider la salle » vaut tours / (tours + TOURS_MOITIE) : 0.5 à 15 tours, et elle continue
# de baisser à chaque point d'attaque même au-delà de 30 tours (un plafond la rendait aveugle :
# 45 et 30 tours valaient tous les deux 1, l'attaque ne servait plus face aux 3 Orcs).
TOURS_MOITIE = 15.0
# Aucun coup possible même sur un 6 : la salle ne se vide pas.
TOURS_SANS_COUP = 200.0


def _feature(index: int, name: str, description: str, neg_1: str, pos_1: str) -> dict[str, int | str]:
    return {"index": index, "name": name, "description": description, "neg_1": neg_1, "pos_1": pos_1}


def _schema_dices() -> list[dict[str, int | str]]:
    rows = [
        ("level_progress", "Progression dans le donjon (étage / total)",
         "Constant pendant le choix des dés", "Constant pendant le choix des dés"),
        ("hp_ratio", "PV actuels / PV max",
         "Constant pendant le choix des dés", "Constant pendant le choix des dés"),
        ("alive_monsters_ratio", "Monstres vivants / 4",
         "Constant pendant le choix des dés", "Constant pendant le choix des dés"),
        ("min_travel_cost", "Coût de trajet réel (Dijkstra) vers le monstre le plus proche / 15",
         "Constant pendant le choix des dés", "Constant pendant le choix des dés"),
        ("move_total", "Move de base + dé assigné / 12",
         "Évite les gros dés en Move", "Met les gros dés en Move"),
        ("attack_total", "Attack de base + dé assigné / 12",
         "Évite les gros dés en Attack", "Met les gros dés en Attack"),
        ("defense_total", "Defense de base + dé assigné / 12",
         "Sacrifie la Defense", "Met les gros dés en Defense"),
        ("monster_attack", "Attaque des monstres de l'étage / 8",
         "Constant pendant le choix des dés", "Constant pendant le choix des dés"),
        ("monster_defense", "Défense des monstres de l'étage / 8",
         "Constant pendant le choix des dés", "Constant pendant le choix des dés"),
        ("monster_range", "Portée des monstres de l'étage / 10",
         "Constant pendant le choix des dés", "Constant pendant le choix des dés"),
        ("useful_hits", "Coups possibles ce tour (attack_total // défense), plafonnés aux PV restants, / 3",
         "Ignore les paliers de défense", "Cherche à franchir les paliers de défense ennemie"),
        ("can_reach_and_hit", "1 si une case à portée de tir d'un monstre est atteignable ce tour",
         "Évite d'engager le combat", "Met juste assez de Move pour arriver à portée"),
        ("survival_shield_score", "Survie face aux monstres menaçants : 1 - dégâts attendus / 6 (+0.2 si 0 dégât)",
         "Ignore les dégâts à venir", "Met le dé nécessaire en Defense pour réduire les dégâts"),
        ("can_reach_and_damage", "1 si une cible est atteignable ET attack_total >= sa défense",
         "Évite de pouvoir frapper ce tour", "Cherche l'assignation qui permet de frapper ce tour"),
        ("low_hp_x_defense", "(1 - PV ratio) x defense_total / 12",
         "Moins de défense quand les PV baissent", "Plus de défense quand les PV baissent"),
        ("far_x_move", "Distance au monstre / 15 x move_total / 12",
         "Moins de Move quand le monstre est loin", "Plus de Move quand le monstre est loin"),
        ("reach_x_attack", "can_reach_and_hit x attack_total / 12",
         "Moins d'attaque quand une cible est à portée", "Plus d'attaque quand une cible est à portée"),
    ]
    return [_feature(i, *row) for i, row in enumerate(rows)]


def _schema_action() -> list[dict[str, int | str]]:
    rows = [
        ("level_progress", "Progression dans le donjon (étage / total)",
         "Pénalise la montée d'étage", "Encourage la montée d'étage"),
        ("hp_ratio", "PV actuels / PV max",
         "Préfère les stats au soin en fin d'étage", "Préfère le soin en fin d'étage"),
        ("critical_hp", "1 si PV <= 2",
         "Ignore l'urgence vitale", "Soigne en urgence à 2 PV ou moins"),
        ("free_neighbors", "Cases orthogonales voisines marchables / 4",
         "Se colle aux murs", "Reste sur les cases dégagées"),
        ("base_move", "Move permanent / 6",
         "N'améliore pas Move", "Améliore Move en fin d'étage"),
        ("base_attack", "Attack permanente / 6",
         "N'améliore pas Attack", "Améliore Attack en fin d'étage"),
        ("base_defense", "Defense permanente / 6",
         "N'améliore pas Defense", "Améliore Defense en fin d'étage"),
        ("base_range", "Range permanente / 6",
         "N'améliore pas Range", "Améliore Range en fin d'étage"),
        ("remaining_move", "Move restant ce tour / 12",
         "Dépense son mouvement", "Garde son mouvement"),
        ("remaining_attack", "Attack restante ce tour / 12",
         "Dépense son attaque", "Garde son attaque"),
        ("real_incoming_damage", "Dégâts des monstres déjà à portée et en vue / 6",
         "Se met à couvert", "S'expose aux tirs"),
        ("is_completely_safe", "1 si aucun monstre n'a portée et vue sur le joueur",
         "Cherche le contact", "Termine son tour hors de portée"),
        ("hits_left", "Coups encore possibles ce tour (attack_total // défense) / 3",
         "Utilise ses coups", "Garde ses coups (inhibe l'attaque)"),
        ("threat_next_turn", "Dégâts des monstres qui pourront frapper après leur déplacement / 6",
         "Fuit les monstres qui vont arriver", "Attend les monstres"),
        ("hit_chance", "Chance qu'un dé permette de toucher le monstre de l'étage (attack + dé >= défense)",
         "Néglige l'attaque face aux monstres solides", "Monte l'attaque face aux monstres solides"),
        ("block_chance", "Chance qu'un dé annule l'attaque d'un monstre (defense + dé > attaque)",
         "Néglige la défense face aux monstres forts", "Monte la défense face aux monstres forts"),
        ("monsters_hp_left", "PV restants de tous les monstres / 10 (coups encore à donner)",
         "Cherche à vider la salle", "Laisse les monstres en vie"),
        ("level_damage_per_turn", "Dégâts moyens par tour si tous les monstres frappent : moyenne sur le dé de (nb x attaque) // (défense + dé) / 6",
         "Monte la défense face aux salles qui frappent fort", "Néglige la défense"),
        ("turns_to_clear", "Tours pour vider la salle : PV des monstres / coups moyens par tour (attaque + dé) // défense, ramené entre 0 et 1 par t / (t + 15)",
         "Monte l'attaque pour finir les salles vite", "Néglige l'attaque"),
        ("survival_ratio", "Part de la salle encaissable : PV / dégâts attendus pour la vider (monstres tués un à un), plafonné à 1",
         "Prend des risques", "Choisit la récompense (soin, défense, attaque) qui fait survivre à la salle"),
    ]
    assert len(rows) == PLAYER_BLOCK_SIZE
    schema = [_feature(i, *row) for i, row in enumerate(rows)]
    for slot in range(MAX_MONSTERS):
        n = slot + 1
        monster_rows = [
            (f"m{n}_alive", f"1 si le monstre #{n} (par distance réelle) est vivant",
             f"Incite à éliminer le monstre #{n}", f"Tolère le monstre #{n}"),
            (f"m{n}_hits_left", f"PV restants du monstre #{n} / 5 (coups à donner)",
             f"Focus le monstre #{n}", f"Évite d'endommager le monstre #{n}"),
            (f"m{n}_path_dist", f"Coût de trajet réel (murs contournés) vers le monstre #{n} / 15",
             f"Se rapproche du monstre #{n}", f"S'éloigne du monstre #{n}"),
            (f"m{n}_can_hit", f"1 si le joueur a le monstre #{n} à portée et en vue",
             f"Évite de viser le monstre #{n}", f"Se place en position de tir sur le monstre #{n}"),
            (f"m{n}_can_be_hit", f"1 si le monstre #{n} a le joueur à portée et en vue",
             f"Évite la zone du monstre #{n}", f"Accepte la zone du monstre #{n}"),
            (f"m{n}_kiting_advantage", f"1 si le joueur touche le monstre #{n} sans être touché",
             f"Ignore le kiting sur le monstre #{n}", f"Cherche à tirer hors de portée du monstre #{n}"),
        ]
        start = PLAYER_BLOCK_SIZE + slot * MONSTER_SLOT_SIZE
        schema.extend(_feature(start + i, *row) for i, row in enumerate(monster_rows))
    return schema


SCHEMA_METADATA = {"weights_dices": _schema_dices(), "weights_action": _schema_action()}


def split_genome(w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Découpe le génome complet en W_dices (DICE_VEC_SIZE) et W_action (ACTION_VEC_SIZE)."""
    return w[:DICE_VEC_SIZE], w[DICE_VEC_SIZE:]


def _weighted_range_distance(x1: int, y1: int, x2: int, y2: int) -> int:
    """Distance géométrique pondérée utilisée par VerifManager.is_in_range (diag=3, ortho=2)."""
    dx, dy = abs(x2 - x1), abs(y2 - y1)
    return min(dx, dy) * 3 + abs(dx - dy) * 2


def _path_cost(monster: Monster, player: AbcPlayer, current_map: Map) -> float:
    """Coût de trajet réel entre un monstre et le joueur (murs contournés, mis en cache par position)."""
    return VerifManager.optimal_travel(monster.posx, monster.posy, player.posx, player.posy, current_map)


def _threat_attack(alive_monsters: list[Monster], player: AbcPlayer, current_map: Map) -> int:
    """
    Somme des attaques des monstres qui pourront frapper le joueur à leur prochaine phase :
    déjà à portée et en vue, ou assez proches pour arriver à portée avec leur déplacement.
    """
    return sum(
        m.attack
        for m in alive_monsters
        if VerifManager.is_in_range(m, player, current_map)
        or _path_cost(m, player, current_map) <= m.move + m.range
    )


def _die_chance(points_needed: int) -> float:
    """Chance qu'un dé à 6 faces donne au moins `points_needed`."""
    return min(1.0, max(0.0, (7 - points_needed) / 6.0))


def _level_outlook(player: AbcPlayer, alive: list[Monster], monster: Monster) -> tuple[float, float, float]:
    """
    Bilan de la salle avec les stats permanentes du joueur (le dé est moyenné sur ses 6 faces) :
    dégâts moyens par tour si tous les monstres frappent, tours pour vider la salle, et part de la
    salle que les PV permettent d'encaisser. Il change avec la récompense choisie : c'est ce qui
    la rend comparable au soin.

    Les monstres meurent un à un : en moyenne, (n + 1) / 2n d'entre eux frappent pendant la salle.
    """
    total_attack = len(alive) * monster.attack
    damage = sum(total_attack // (player.defense + die) for die in range(1, 7)) / 6.0
    hits = sum((player.attack + die) // max(1, monster.defense) for die in range(1, 7)) / 6.0
    hp_left = sum(m.hp for m in alive)
    turns = hp_left / hits if hits > 0 else TOURS_SANS_COUP
    n = max(1, len(alive))
    expected_taken = turns * damage * (n + 1) / (2 * n)
    survival = 1.0 if expected_taken <= 0 else min(1.0, max(0, player.hp) / expected_taken)
    return (
        min(1.0, damage / 6.0),
        turns / (turns + TOURS_MOITIE),
        survival,
    )


def precompute_dice_context(board: Board, max_move_total: int) -> dict[str, int | float]:
    """
    Pré-calcule une seule fois avant les permutations de dés ce qui ne dépend pas de l'assignation :
    - min_travel_cost : coût de trajet vers le monstre le plus proche ;
    - min_cost_to_hit : coût minimal pour atteindre une case à portée de tir ;
    - threat_attack : attaque totale des monstres qui pourront frapper le joueur.
    """
    current_map = board.current_map
    if current_map is None or board.current_map_index is None:
        raise ValueError("Aucune carte active sur le Board (current_map est None).")

    player = board.players[0]
    alive_monsters = [m for m in current_map.monsters if m.hp > 0]

    if not alive_monsters:
        return {"min_travel_cost": 0, "min_cost_to_hit": float("inf"), "threat_attack": 0}

    costs = [_path_cost(m, player, current_map) for m in alive_monsters]
    finite_costs = [c for c in costs if c != float("inf")]
    min_travel_cost = int(min(finite_costs)) if finite_costs else int(DISTANCE_MAX)

    # Un seul Dijkstra avec le mouvement maximal possible du tour
    player_max_move = player.model_copy()
    player_max_move.move_total = max_move_total
    reachable = VerifManager.reachable_tiles(player_max_move, current_map)
    reachable[(player.posx, player.posy)] = 0

    min_cost_to_hit = float("inf")
    rng = player.range_total
    for (tx, ty), cost in reachable.items():
        if cost >= min_cost_to_hit:
            continue
        if any(_weighted_range_distance(tx, ty, m.posx, m.posy) <= rng for m in alive_monsters):
            min_cost_to_hit = cost

    return {
        "min_travel_cost": min_travel_cost,
        "min_cost_to_hit": min_cost_to_hit,
        "threat_attack": _threat_attack(alive_monsters, player, current_map),
    }


def board_to_dice_vector(board: Board, context: dict[str, int | float] | None = None) -> np.ndarray:
    """
    Vecteur S_dices utilisé pendant StateAssignDice.
    Réutilise `context` s'il est fourni pour éviter tout recalcul Dijkstra entre les permutations.
    """
    if board.current_map is None or board.current_map_index is None:
        raise ValueError("Aucune carte active sur le Board (current_map est None).")

    current_map = board.current_map
    total_levels = max(1, len(board.grids) - 1)

    player = board.players[0]
    base_monster = current_map.grid.monster
    alive_monsters = [m for m in current_map.monsters if m.hp > 0]

    if context is None:
        context = precompute_dice_context(board, player.move_total)

    hp_ratio = player.hp / max(1, player.max_hp)
    travel = min(1.0, context["min_travel_cost"] / DISTANCE_MAX)
    can_reach_and_hit = 1.0 if context["min_cost_to_hit"] <= player.move_total else 0.0
    hits = player.attack_total // max(1, base_monster.defense)
    can_damage = 1.0 if can_reach_and_hit and hits >= 1 else 0.0
    useful_hits = min(hits, sum(m.hp for m in alive_monsters)) / 3.0

    # Dégâts attendus : seuls les monstres qui pourront frapper comptent (somme // défense)
    threat_attack = int(context["threat_attack"])
    expected_dmg = threat_attack // max(1, player.defense_total)
    zero_dmg_shield = 1.0 if player.defense_total > threat_attack else 0.0

    move_n = player.move_total / 12.0
    attack_n = player.attack_total / 12.0
    defense_n = player.defense_total / 12.0

    return np.array([
        board.current_map_index / total_levels,                         # [0]
        hp_ratio,                                                       # [1]
        len(alive_monsters) / MAX_MONSTERS,                             # [2]
        travel,                                                         # [3]
        move_n,                                                         # [4]
        attack_n,                                                       # [5]
        defense_n,                                                      # [6]
        base_monster.attack / 8.0,                                      # [7]
        base_monster.defense / 8.0,                                     # [8]
        base_monster.range / 10.0,                                      # [9]
        useful_hits,                                                    # [10]
        can_reach_and_hit,                                              # [11]
        1.0 - min(1.0, expected_dmg / 6.0) + 0.2 * zero_dmg_shield,     # [12]
        can_damage,                                                     # [13]
        (1.0 - hp_ratio) * defense_n,                                   # [14]
        travel * move_n,                                                # [15]
        can_reach_and_hit * attack_n,                                   # [16]
    ], dtype=np.float32)


def board_to_action_vector(board: Board, max_monsters: int = MAX_MONSTERS) -> np.ndarray:
    """
    Vecteur S_action utilisé pendant StatePlayer et StateEndLvl.
    Les monstres sont rangés par coût de trajet réel (murs contournés) depuis le joueur.
    """
    if board.current_map is None or board.current_map_index is None:
        raise ValueError("Aucune carte active sur le Board (current_map est None).")

    current_map = board.current_map
    tiles = current_map.grid.tiles
    height = len(tiles)
    width = len(tiles[0]) if height > 0 else 1
    total_levels = max(1, len(board.grids) - 1)

    player = board.players[0]
    base_monster = current_map.grid.monster

    free_neighbors = sum(
        1
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
        if 0 <= player.posy + dy < height
        and 0 <= player.posx + dx < width
        and tiles[player.posy + dy][player.posx + dx].walkable
    )

    alive = [m for m in current_map.monsters if m.hp > 0]
    paths = {id(m): _path_cost(m, player, current_map) for m in alive}
    alive.sort(key=lambda m: paths[id(m)])

    # Dégâts des monstres déjà à portée et en vue (portée + Bresenham), et de ceux qui vont arriver
    in_range = [VerifManager.is_in_range(m, player, current_map) for m in alive]
    incoming_attack = sum(m.attack for m, hit in zip(alive, in_range) if hit)
    defense = max(1, player.defense_total)
    real_damage = incoming_attack // defense
    threat_damage = _threat_attack(alive, player, current_map) // defense

    hp_ratio = player.hp / max(1, player.max_hp)

    player_vec = [
        board.current_map_index / total_levels,                         # [0]
        hp_ratio,                                                       # [1]
        1.0 if player.hp <= 2 else 0.0,                                 # [2]
        free_neighbors / 4.0,                                           # [3]
        player.move / 6.0,                                              # [4]
        player.attack / 6.0,                                            # [5]
        player.defense / 6.0,                                           # [6]
        player.range / 6.0,                                             # [7]
        player.move_total / 12.0,                                       # [8]
        player.attack_total / 12.0,                                     # [9]
        min(1.0, real_damage / 6.0),                                    # [10]
        1.0 if incoming_attack == 0 else 0.0,                           # [11]
        min(1.0, (player.attack_total // max(1, base_monster.defense)) / 3.0),  # [12]
        min(1.0, threat_damage / 6.0),                                  # [13]
        _die_chance(base_monster.defense - player.attack),             # [14]
        _die_chance(base_monster.attack - player.defense + 1),         # [15]
        min(1.0, sum(m.hp for m in alive) / 10.0),                      # [16]
        *_level_outlook(player, alive, base_monster),                   # [17] [18] [19]
    ]

    monsters_vec: list[float] = []
    for i in range(max_monsters):
        if i < len(alive):
            m = alive[i]
            can_hit = 1.0 if VerifManager.is_in_range(player, m, current_map) else 0.0
            can_be_hit = 1.0 if in_range[i] else 0.0
            monsters_vec.extend([
                1.0,
                min(1.0, m.hp / MONSTER_HP_MAX),
                min(1.0, paths[id(m)] / DISTANCE_MAX),
                can_hit,
                can_be_hit,
                1.0 if (can_hit and not can_be_hit) else 0.0,
            ])
        else:
            monsters_vec.extend([0.0] * MONSTER_SLOT_SIZE)

    return np.array(player_vec + monsters_vec, dtype=np.float32)
