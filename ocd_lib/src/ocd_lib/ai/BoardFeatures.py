from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.ai.FeatureConfig import FeatureConfig
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


class BoardFeatures:
    """
    Turn a board into the vectors the bot scores: what it sees of the game.
    It is the same computation as the training (test_ia/convertor.py), for the features
    the genome was trained with.

    Attributes:
        config (FeatureConfig): The features to build.

    Methods:
        action_vector(self, board: Board, player_index: int = 0) -> list[float]:
            The vector of a board during the turn of the player (after the monsters answer).
        reward_vector(self, board: Board, player_index: int = 0) -> list[float]:
            The vector of a board at the end of a level, after a reward (with the levels to come).
    """

    # Valeur moyenne d'un dé : le move d'un tour est move de base + dé
    MEAN_DIE = 3.5
    DISTANCE_MAX = 15.0
    # Marge de menace (en points de déplacement) au-delà de laquelle être plus loin ne change rien
    THREAT_MARGIN_MAX = 6.0
    # Nombre de cases de repli à partir duquel en avoir plus ne change rien
    ESCAPE_MAX = 8.0
    HALF_TURNS = 15.0
    TURNS_WITHOUT_HIT = 200.0
    # Prochains tours gardés en mémoire (vidée une fois pleine)
    MEMORY_SIZE = 20_000

    def __init__(self, config: FeatureConfig) -> None:
        """
        Create the features of a genome.

        Args:
            config (FeatureConfig): The features the genome was trained with.
        """
        self.config = config
        # Le prochain tour ne dépend que des positions et des stats de base, pas des dés du tour : le bot
        # le recalculait à l'identique pour chaque façon de placer ses dés (la moitié du temps d'une partie).
        self._next_turns: dict[tuple[object, ...], list[float]] = {}

    # ------------------------------------------------------------------
    # Vecteur d'action
    # ------------------------------------------------------------------

    def action_vector(self, board: Board, player_index: int = 0) -> list[float]:
        """
        The vector of a board during the turn of the player, or after the monsters answer.
        With two players (first duo genomes, without full_threat), the threat only counts the monsters
        that target this player.

        Args:
            board (Board): The board, with a current map.
            player_index (int): The index of the player seen by the vector. Default: 0

        Returns:
            list[float]: The features, in the order of the action weights.

        Raises:
            ValueError: If the board has no current map.
        """
        current_map = board.current_map
        if current_map is None or board.current_map_index is None:
            raise ValueError("The board has no current map.")

        tiles = current_map.grid.tiles
        height = len(tiles)
        width = len(tiles[0]) if height > 0 else 1
        total_levels = max(1, len(board.grids) - 1)
        player = board.players[player_index]
        base_monster = current_map.grid.monster

        free_neighbors = sum(
            1
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
            if 0 <= player.posy + dy < height
            and 0 <= player.posx + dx < width
            and tiles[player.posy + dy][player.posx + dx].walkable
        )

        alive = [m for m in current_map.monsters if m.hp > 0]
        targeted = self._targeted(alive, player_index, current_map)
        can_be_hits_all = [self._hits_me(m, player, player_index, current_map) for m in alive]
        incoming_attack = sum(m.attack for m, can_be_hit in zip(alive, can_be_hits_all) if can_be_hit)
        defense = max(1, player.defense_total)
        real_damage = incoming_attack // defense
        threat_attack = self._threat_attack(targeted, player, current_map)
        threat_damage = threat_attack // defense

        hp_ratio = max(0.0, player.hp) / max(1, player.max_hp)

        # 1. État du joueur en combat
        vector = [
            hp_ratio,
            (1.0 - hp_ratio) ** 2,
            1.0 if player.hp <= 2 else 0.0,
            free_neighbors / 4.0,
            player.move_total / 12.0,
            player.attack_total / 12.0,
            min(1.0, real_damage / 6.0),
            min(1.0, threat_damage / 6.0),
            1.0 if incoming_attack == 0 else 0.0,
        ]
        if self.config.level_progress:
            vector.append(board.current_map_index / total_levels)

        if not alive:
            # 2. Monstres, 3. menace relative, 4. prochain tour : salle vide
            vector += [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0]
            if self.config.relatives:
                vector += [1.0, 0.0, 0.0]
            if self.config.next_turn:
                vector += [1.0, 1.0, 0.0, 1.0]
            return (
                vector + self._skill(player) + self._partner(board, player_index, current_map, alive)
                + self._cooperation(player_index, current_map, alive, vector[6], vector[7], threat_attack)
            )

        # 2. Monstres agrégés (invariants par permutation)
        base_hp = max(1, base_monster.hp)
        hp_ratios = [m.hp / base_hp for m in alive]
        path_dists = [self._path_cost(m, player, current_map) for m in alive]
        finite_paths = [p for p in path_dists if p != float("inf")]
        min_path = min(finite_paths) if finite_paths else self.DISTANCE_MAX
        geom_dists = [self._range_distance(player.posx, player.posy, m.posx, m.posy) for m in alive]
        can_hits = [VerifManager.is_in_range(player, m, current_map) for m in alive]
        can_be_hits = can_be_hits_all
        in_range_hps = [hp for hp, can_hit in zip(hp_ratios, can_hits) if can_hit]

        vector += [
            len(alive) / 4.0,
            sum(hp_ratios) / 4.0,
            min(hp_ratios),
            min(in_range_hps) if in_range_hps else 1.0,
            min(1.0, min_path / self.DISTANCE_MAX),
            min(1.0, (sum(geom_dists) / len(geom_dists)) / self.DISTANCE_MAX),
            sum(1 for can_hit in can_hits if can_hit) / 4.0,
            sum(1 for can_be_hit in can_be_hits if can_be_hit) / 4.0,
            1.0 if any(ch and not cbh for ch, cbh in zip(can_hits, can_be_hits)) else 0.0,
        ]

        # 3. Menace relative aux stats des monstres
        if self.config.relatives:
            # par identité : deux monstres aux mêmes champs restent deux monstres
            targeted_ids = {id(m) for m in targeted}
            margins = [p - (m.move + m.range) for p, m in zip(path_dists, alive) if id(m) in targeted_ids]
            safe_kite = any(
                can_hit and (id(m) not in targeted_ids or not self._can_threaten(m, player, current_map))
                for can_hit, m in zip(can_hits, alive)
            )
            if self.config.lethal_mean_defense:
                lethal = threat_attack // (player.defense + self.MEAN_DIE) >= player.hp
            else:
                lethal = threat_damage >= player.hp
            vector += [
                self._clip(min(margins) / self.THREAT_MARGIN_MAX) if margins else 1.0,
                1.0 if safe_kite else 0.0,
                1.0 if lethal else 0.0,
            ]

        # 4. Ce que le joueur pourra faire au prochain tour
        if self.config.next_turn:
            vector += self._remembered_next_turn(board.current_map_index, player, alive, targeted, current_map, threat_attack)
        return (
            vector + self._skill(player) + self._partner(board, player_index, current_map, alive)
            + self._cooperation(player_index, current_map, alive, vector[6], vector[7], threat_attack)
        )

    def _targeting(self, player_count: int) -> bool:
        """
        Whether the monsters are split between the players: a first duo genome (without full_threat)
        on a board with several players. The threat then only counts the monsters that target the player,
        and the levels to come share their monsters.
        """
        return self.config.duo and not self.config.full_threat and player_count > 1

    def _targeted(self, alive: list[AbcEntity], player_index: int, current_map: Map) -> list[AbcEntity]:
        """
        The monsters that come for this player: all of them, or with a first duo genome the ones whose
        closest player it is (a monster walks toward the closest player, see MonsterManager).
        """
        if not self._targeting(len(current_map.players)):
            return alive
        return [m for m in alive if VerifManager.more_close_player(m, current_map) == player_index]

    def _hits_me(self, monster: AbcEntity, player: AbcPlayer, player_index: int, current_map: Map) -> bool:
        """The monster hits this player now: in range, and its target (closest player it can hit) for a first duo genome."""
        if not VerifManager.is_in_range(monster, player, current_map):
            return False
        if not self._targeting(len(current_map.players)):
            return True
        return VerifManager.more_close_attackable_player(monster, current_map) == player_index

    def _partner(self, board: Board, player_index: int, current_map: Map, alive: list[AbcEntity]) -> list[float]:
        """
        6. The partner (duo genome): alive, health, distance (real path) and monsters in its range that
        it can pierce (attack + mean die). They change with the choices of the player: the monsters it
        takes on itself, the ones it leaves to the partner.
        """
        if not self.config.duo:
            return []
        others = [i for i in range(len(current_map.players)) if i != player_index]
        if not others:
            return [0.0, 0.0, 1.0, 0.0]
        player = current_map.players[player_index]
        partner = current_map.players[others[0]]
        if partner.hp <= 0:
            return [0.0, 0.0, 1.0, 0.0]
        distance = VerifManager.optimal_travel(player.posx, player.posy, partner.posx, partner.posy, current_map)
        pierce = partner.attack + self.MEAN_DIE
        in_range = sum(
            1 for m in alive
            if VerifManager.is_in_range(partner, m, current_map)
            and pierce >= m.defense
        )
        return [
            1.0,
            partner.hp / max(1, partner.max_hp),
            min(1.0, distance / self.DISTANCE_MAX),
            in_range / 4.0,
        ]

    def _cooperation(
        self,
        player_index: int,
        current_map: Map,
        alive: list[AbcEntity],
        damage: float,
        threat: float,
        threat_attack: int,
    ) -> list[float]:
        """
        7. The partner and the team (cooperation genome): threat and lethal threat on the partner (every
        monster that can reach it, as for the player: the target of a monster changes as soon as one of the
        players moves), danger for the team (both can die), share of the monsters whose closest player is
        the player, monsters both players can hit, monsters the partner can finish (in its range, killed by
        one hit with a mean die), distance to the partner. Then the damage, threat and lethal threat of the player
        again when the partner is dead: the player is alone and its death ends the game, a linear genome
        needs other weights for it. damage and threat are the features of the player (already / 6).
        """
        if not self.config.cooperation:
            return []
        player = current_map.players[player_index]
        lethal = 1.0 if threat_attack // (player.defense + self.MEAN_DIE) >= player.hp else 0.0
        others = [i for i in range(len(current_map.players)) if i != player_index]
        if not others or current_map.players[others[0]].hp <= 0:
            return [0.0, 0.0, lethal, len(alive) / 4.0, 0.0, 0.0, 1.0, damage, threat, lethal]
        partner = current_map.players[others[0]]
        partner_attack = self._threat_attack(alive, partner, current_map)
        partner_lethal = 1.0 if partner_attack // (partner.defense + self.MEAN_DIE) >= partner.hp else 0.0
        partner_hits = [m for m in alive if VerifManager.is_in_range(partner, m, current_map)]
        distance = VerifManager.optimal_travel(player.posx, player.posy, partner.posx, partner.posy, current_map)
        return [
            min(1.0, (partner_attack // max(1, partner.defense_total)) / 6.0),
            partner_lethal,
            lethal * partner_lethal,
            sum(1 for m in alive if VerifManager.more_close_player(m, current_map) == player_index) / 4.0,
            sum(1 for m in partner_hits if VerifManager.is_in_range(player, m, current_map)) / 4.0,
            sum(1 for m in partner_hits if m.hp * m.defense <= partner.attack + self.MEAN_DIE) / 4.0,
            min(1.0, distance / self.DISTANCE_MAX),
            0.0,
            0.0,
            0.0,
        ]

    def _skill(self, player: AbcPlayer) -> list[float]:
        """5. Whether the skill can still be used (a player without skill never has one)."""
        if not self.config.skill:
            return []
        return [1.0 if player.skill(0) is not None and player.skill_available else 0.0]

    def _remembered_next_turn(
        self,
        level: int,
        player: AbcPlayer,
        alive: list[AbcEntity],
        targeted: list[AbcEntity],
        current_map: Map,
        threat_attack: int,
    ) -> list[float]:
        """_next_turn, computed once for the same level, entities and base stats of the player."""
        targeted_ids = {id(m) for m in targeted}
        key = (
            level,
            player.posx, player.posy, player.move, player.attack, player.defense, player.range, threat_attack,
            tuple((p.posx, p.posy) for p in current_map.players if p is not player and p.hp > 0),
            tuple((m.posx, m.posy, m.hp, m.move, m.range, m.attack, m.defense) for m in alive),
            tuple(id(m) in targeted_ids for m in alive),
        )
        known = self._next_turns.get(key)
        if known is None:
            if len(self._next_turns) >= self.MEMORY_SIZE:
                self._next_turns.clear()
            known = self._next_turn(player, alive, targeted, current_map, threat_attack)
            self._next_turns[key] = known
        return list(known)

    def _next_turn(
        self, player: AbcPlayer, alive: list[AbcEntity], targeted: list[AbcEntity], current_map: Map, threat_attack: int
    ) -> list[float]:
        """Hit, block, kills and escape tiles of the next turn, with a mean die (escape from the targeting monsters)."""
        next_move = player.move + self.MEAN_DIE
        next_attack = player.attack + self.MEAN_DIE
        costs = VerifManager.paths_from(
            player.posx, player.posy, current_map, VerifManager.occupied_tiles(player, current_map)
        )

        firing_cost = float("inf")
        killable: set[int] = set()
        escapes = 0
        monster_tiles = [(i, m.posx, m.posy) for i, m in enumerate(alive)]
        start = (player.posx, player.posy)
        try:
            for tile, cost in costs.items():
                reachable = cost <= next_move
                in_range = [
                    i for i, mx, my in monster_tiles
                    if self._range_distance(tile[0], tile[1], mx, my) <= player.range
                ]
                if not in_range and not reachable:
                    continue
                # Le joueur est placé sur la case pour tester ligne de vue et menace (sur une copie)
                player.posx, player.posy = tile
                hits = [i for i in in_range if VerifManager.has_line_of_sight(player, alive[i], current_map)]
                if hits:
                    firing_cost = min(firing_cost, cost)
                if reachable:
                    killable.update(i for i in hits if alive[i].hp * alive[i].defense <= next_attack)
                    if not any(self._can_threaten(m, player, current_map) for m in targeted):
                        escapes += 1
        finally:
            player.posx, player.posy = start

        hit_margin = (next_move - firing_cost) / self.THREAT_MARGIN_MAX if firing_cost != float("inf") else -1.0
        # La riposte est annulée si défense + dé > attaque cumulée (dégâts = attaque // défense)
        block = 1.0 if threat_attack == 0 else self._die_chance(threat_attack - player.defense + 1)
        return [
            self._clip(hit_margin),
            block,
            len(killable) / 4.0,
            min(1.0, escapes / self.ESCAPE_MAX),
        ]

    # ------------------------------------------------------------------
    # Vecteur de récompense
    # ------------------------------------------------------------------

    def reward_vector(self, board: Board, player_index: int = 0) -> list[float]:
        """
        The vector of a board at the end of a level, after a reward: the player against the next level.
        With a first duo genome (without full_threat), the monsters of the levels to come are shared
        between the players.

        Args:
            board (Board): The board, with a current level.
            player_index (int): The index of the player seen by the vector. Default: 0

        Returns:
            list[float]: The features, in the order of the reward weights.

        Raises:
            ValueError: If the board has no current level.
        """
        if board.current_map_index is None:
            raise ValueError("The board has no current level.")

        player = board.players[player_index]
        share = len(board.players) if self._targeting(len(board.players)) else 1
        next_index = min(board.current_map_index + 1, len(board.grids) - 1)
        next_grid = board.grids[next_index]
        next_monster = next_grid.monster
        next_count = max(1, self._monster_count(next_grid)) / share

        hp_ratio = max(0.0, player.hp) / max(1, player.max_hp)
        damage, turns, survival = self._level_outlook(player, next_count, next_monster)

        vector = [
            hp_ratio,
            (1.0 - hp_ratio) ** 2,
            1.0 if player.hp <= 2 else 0.0,
            player.move / 6.0,
            player.attack / 6.0,
            player.defense / 6.0,
            player.range / 6.0,
            1.0 if (player.attack + 4) >= next_monster.defense else 0.0,
            1.0 if (player.defense + 4) >= next_monster.attack else 0.0,
            self._die_chance(next_monster.defense - player.attack),
            self._die_chance(next_monster.attack - player.defense + 1),
            damage,
            turns,
            survival,
        ]
        if self.config.placement:
            outrange = player.range > next_monster.range
            mean_move = player.move + self.MEAN_DIE
            vector += [
                self._clip((player.range - next_monster.range) / 4.0),
                1.0 if outrange else 0.0,
                self._clip((mean_move - next_monster.move) / 6.0),
                1.0 if outrange and mean_move >= next_monster.move else 0.0,
            ]
        remaining = board.grids[board.current_map_index + 1:] or [next_grid]
        if self.config.hardest_kill_time:
            hardest = max((grid.monster for grid in remaining), key=lambda monster: monster.defense)
            hits = sum((player.attack + die) // max(1, hardest.defense) for die in range(1, 7)) / 6.0
            turns = hardest.hp / hits if hits > 0 else self.TURNS_WITHOUT_HIT
            vector.append(turns / (turns + self.HALF_TURNS))
        outlooks = [
            self._level_outlook(player, max(1, self._monster_count(grid)) / share, grid.monster) for grid in remaining
        ]
        if self.config.remaining_levels:
            vector.append(sum(outlook[1] for outlook in outlooks) / len(outlooks))
        if self.config.remaining_damage:
            vector.append(sum(outlook[0] for outlook in outlooks) / len(outlooks))
        if self.config.range_skill:
            has_skill = isinstance(player.skill(0), RangerAction)
            vector.append(self._die_chance(next_monster.range - player.range + 1) if has_skill else 0.0)
        if self.config.duo:
            # La meilleure chance de percer de l'équipe : mon attaque compte moins si le partenaire perce déjà
            vector.append(max(self._die_chance(next_monster.defense - p.attack) for p in board.players))
        if self.config.cooperation:
            vector += self._team_reward(board, player_index, next_monster, self._monster_count(next_grid))
        return vector

    def _team_reward(self, board: Board, player_index: int, next_monster: AbcEntity, count: int) -> list[float]:
        """
        The team against the next level (cooperation genome): the best chances to pierce and to tank the
        next monster between the players (one player enough), the time to clear the next level with the
        attacks of both, and how close the stats of the player are to the partner's (cosine of the
        attack, defense, range and move once their mean is removed: 1 for the same build, -1 for opposite
        ones, 0 without a partner).
        """
        players = board.players
        hits = sum(
            sum((p.attack + die) // max(1, next_monster.defense) for die in range(1, 7)) / 6.0 for p in players
        )
        turns = max(1, count) * next_monster.hp / hits if hits > 0 else self.TURNS_WITHOUT_HIT
        others = [p for i, p in enumerate(players) if i != player_index]
        return [
            max(self._die_chance(next_monster.defense - p.attack) for p in players),
            max(self._die_chance(next_monster.attack - p.defense + 1) for p in players),
            turns / (turns + self.HALF_TURNS),
            self._build_similarity(players[player_index], others[0]) if others else 0.0,
        ]

    @staticmethod
    def _build_similarity(player: AbcPlayer, partner: AbcPlayer) -> float:
        """Cosine of the stats of two players once their mean is removed (0 if one has all its stats equal)."""
        profiles = []
        for p in (player, partner):
            stats = [p.attack, p.defense, p.range, p.move]
            mean = sum(stats) / len(stats)
            profiles.append([stat - mean for stat in stats])
        mine, theirs = profiles
        norms = sum(x * x for x in mine) ** 0.5 * sum(x * x for x in theirs) ** 0.5
        return sum(a * b for a, b in zip(mine, theirs)) / norms if norms > 0 else 0.0

    @staticmethod
    def _monster_count(grid: Grid) -> int:
        """The number of monsters of a level (their spawn tiles)."""
        return sum(1 for row in grid.tiles for tile in row if tile.spawn_monster)

    def _level_outlook(self, player: AbcPlayer, count: float, monster: AbcEntity) -> tuple[float, float, float]:
        """Estimated damage per turn, length and survival of a level, from the base stats (count: monsters on the player)."""
        total_attack = count * monster.attack
        damage = sum(total_attack // max(1, player.defense + die) for die in range(1, 7)) / 6.0
        hits = sum((player.attack + die) // max(1, monster.defense) for die in range(1, 7)) / 6.0
        turns = (count * monster.hp) / hits if hits > 0 else self.TURNS_WITHOUT_HIT
        expected_taken = turns * damage * (count + 1) / (2 * count)
        survival = 1.0 if expected_taken <= 0 else min(1.0, max(0, player.hp) / expected_taken)
        return (
            min(1.0, damage / 6.0),
            turns / (turns + self.HALF_TURNS),
            survival,
        )

    # ------------------------------------------------------------------
    # Outils
    # ------------------------------------------------------------------

    @staticmethod
    def _path_cost(monster: AbcEntity, player: AbcPlayer, current_map: Map) -> float:
        """Cost of the real path between a monster and the player (around the walls)."""
        return VerifManager.optimal_travel(monster.posx, monster.posy, player.posx, player.posy, current_map)

    @staticmethod
    def _can_threaten(monster: AbcEntity, player: AbcPlayer, current_map: Map) -> bool:
        """The monster is already in range, or can get in range during its turn."""
        return (
            VerifManager.is_in_range(monster, player, current_map)
            or BoardFeatures._path_cost(monster, player, current_map) <= monster.move + monster.range
        )

    @staticmethod
    def _threat_attack(alive: list[AbcEntity], player: AbcPlayer, current_map: Map) -> int:
        """Sum of the attacks of the monsters that can hit the player during their turn."""
        return sum(m.attack for m in alive if BoardFeatures._can_threaten(m, player, current_map))

    @staticmethod
    def _range_distance(x1: int, y1: int, x2: int, y2: int) -> int:
        """Distance used by the range: 2 per straight step, 3 per diagonal step."""
        dx, dy = abs(x2 - x1), abs(y2 - y1)
        return min(dx, dy) * 3 + abs(dx - dy) * 2

    @staticmethod
    def _die_chance(points_needed: float) -> float:
        """Probability that a six-sided die gives at least `points_needed`."""
        return min(1.0, max(0.0, (7 - points_needed) / 6.0))

    @staticmethod
    def _clip(value: float) -> float:
        """The value kept between -1 and 1."""
        return max(-1.0, min(1.0, value))
