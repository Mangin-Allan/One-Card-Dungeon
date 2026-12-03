import heapq

from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from pydantic import BaseModel


class VerifManager(BaseModel):
    """
    The manager of geometric and trajectory checks.
    It handles the line of sight (Bresenham), the attack range, the validity
    of the moves and the smart targeting by shortest path (Dijkstra).

    Attributes:
        None

    Methods:
        has_line_of_sight(entity1: AbcEntity, entity2: AbcEntity, map: Map) -> bool:
            Check if there is a direct line of sight between two entities.
        is_in_range(entity1: AbcEntity, entity2: AbcEntity, map: Map) -> bool:
            Check if the second entity is in range and in line of sight of the first one.
        is_valid_movement(entity: AbcEntity, new_x: int, new_y: int, map: Map) -> bool:
            Check if an entity can move to the given tile.
        reachable_tiles(entity: AbcEntity, map: Map) -> dict[tuple[int, int], int]:
            The tiles the entity can move to now, with the cost of the cheapest path.
        occupied_tiles(entity: AbcEntity, map: Map) -> set[tuple[int, int]]:
            The tiles taken by the other live entities.
        paths_from(start_x: int, start_y: int, map: Map, blocked) -> dict[tuple[int, int], int]:
            The cost of the cheapest path from a tile to every tile, without move limit.
        more_close_player(entity: AbcEntity, map: Map) -> int:
            Find the index of the player closest to the entity.
        more_close_attackable_player(entity: AbcEntity, map: Map) -> int:
            Find the index of the closest player the entity can hit right now.
    """

    @staticmethod
    def has_line_of_sight(entity1: AbcEntity, entity2: AbcEntity, map: Map) -> bool:
        """
        Check if there is a direct line of sight (without wall or obstacle) between two entities.
        It walks the exact line between the centers of the two tiles (like Bresenham).
        When the line passes exactly between two tiles (through a corner), the sight goes
        through if at least one of the two tiles is walkable. That makes the check symmetric:
        A sees B if and only if B sees A.
        It acts as the "eyes" of the monster: a direct line that checks if the sight is blocked by an obstacle.

        Args:
            entity1 (AbcEntity): The entity that looks.
            entity2 (AbcEntity): The entity that is looked at.
            map (Map): The map on which the entities are.

        Returns:
            bool: True if the line of sight is clear, False otherwise.
        """
        # --- 1. Récupération de la grille et des coordonnées de départ/arrivée ---
        # La vue ne dépend que de la grille et des deux cases : elle est gardée sur la grille
        grid = map.grid
        x1, y1 = entity1.posx, entity1.posy
        x2, y2 = entity2.posx, entity2.posy
        key = (x1, y1, x2, y2)
        known = grid.sights.get(key)
        if known is None:
            known = VerifManager._trace_sight(grid.walkable_map, x1, y1, x2, y2)
            grid.sights[key] = known
        return known

    @staticmethod
    def _trace_sight(walkable: list[list[bool]], x1: int, y1: int, x2: int, y2: int) -> bool:
        """The line of sight between two tiles, walked tile by tile (see has_line_of_sight)."""
        # Calcul des deltas absolus et du sens (+1 ou -1) sur chaque axe
        delta_x = abs(x2 - x1)
        delta_y = abs(y2 - y1)
        step_x = 1 if x1 < x2 else -1
        step_y = 1 if y1 < y2 else -1

        # --- 2. Choix de l'axe principal (celui qui avance d'une case à chaque pas) ---
        steps = max(delta_x, delta_y)
        minor_delta = min(delta_x, delta_y)
        x_is_major = delta_x >= delta_y

        # --- 3. Traçage du rayon case par case ---
        for i in range(steps + 1):
            # Position exacte sur l'axe secondaire : i * minor_delta / steps (en entiers, x2)
            double_offset = 2 * i * minor_delta
            if steps and double_offset % steps == 0 and (double_offset // steps) % 2 == 1:
                # Le rayon passe pile entre deux cases : on garde les deux candidates
                offsets = [(double_offset // steps - 1) // 2, (double_offset // steps + 1) // 2]
            else:
                # Sinon on prend la case la plus proche du rayon
                offsets = [(double_offset + steps) // (2 * steps) if steps else 0]

            candidates = [
                (x1 + i * step_x, y1 + offset * step_y) if x_is_major
                else (x1 + offset * step_x, y1 + i * step_y)
                for offset in offsets
            ]

            # Le rayon est bloqué seulement si toutes les cases candidates sont des murs
            if not any(walkable[y][x] for x, y in candidates):
                return False

        # Le rayon atteint la cible sans encombre : la vue est dégagée
        return True

    @staticmethod
    def is_in_range(entity1: AbcEntity, entity2: AbcEntity, map: Map) -> bool:
        """
        Check if entity2 is both in the attack range of entity1 AND in its line of sight.
        Costs: 2 points for an orthogonal step, 3 points for a diagonal step.
        It acts as the "arm" of the entity: it checks if the weapon reaches far enough,
        and if the hit can be done without hitting a wall.

        Args:
            entity1 (AbcEntity): The attacking entity.
            entity2 (AbcEntity): The targeted entity.
            map (Map): The map on which the entities are.

        Returns:
            bool: True if entity2 can be hit by entity1, False otherwise.
        """
        # --- 1. Calcul de la distance géométrique pondérée ---
        delta_x = abs(entity2.posx - entity1.posx)
        delta_y = abs(entity2.posy - entity1.posy)

        # Combinaison des pas diagonaux (coût 3) et orthogonaux restants (coût 2)
        distance = min(delta_x, delta_y) * 3 + abs(delta_x - delta_y) * 2

        # --- 2. Contrôle du dépassement de la portée maximale ---
        # A player can have extra range this turn (the ranger's skill)
        available_range = entity1.range_total if isinstance(entity1, AbcPlayer) else entity1.range
        if distance > available_range:
            return False

        # --- 3. Vérification de l'absence d'obstacles sur le trajet ---
        return VerifManager.has_line_of_sight(entity1, entity2, map)

    @staticmethod
    def is_valid_movement(
        entity: AbcEntity,
        new_x: int,
        new_y: int,
        map: Map,
        max_distance: int | None = None,
    ) -> bool:
        """
        Check if an entity is allowed to move to the tile (new_x, new_y).
        The tile must be in the grid, in the move range, walkable and free (a dead monster,
        still on the map until the end of the turn, does not take its tile).
        For a player (without max_distance), the move range is the cost of the cheapest path,
        around the walls and the other entities (see reachable_tiles).

        Args:
            entity (AbcEntity): The entity that wants to move.
            new_x (int): The x position of the destination.
            new_y (int): The y position of the destination.
            map (Map): The map on which the entity is.
            max_distance (int | None): An optional maximum allowed movement cost.

        Returns:
            bool: True if the move is valid, False otherwise.
        """
        tiles = map.grid.tiles

        # --- 1. Sécurité : Vérification du respect des limites de la grille ---
        if not (0 <= new_x < len(tiles[0]) and 0 <= new_y < len(tiles)):
            return False

        # Le joueur suit le chemin le moins cher : il ne traverse ni les murs ni les monstres
        if isinstance(entity, AbcPlayer) and max_distance is None:
            return (new_x, new_y) in VerifManager.reachable_tiles(entity, map)

        # --- 2. Calcul du coût de déplacement vers la cible ---
        delta_x = abs(new_x - entity.posx)
        delta_y = abs(new_y - entity.posy)
        distance = min(delta_x, delta_y) * 3 + abs(delta_x - delta_y) * 2
        if max_distance is not None:
            available_move = max_distance
        else:
            available_move = (
                entity.move_total if isinstance(entity, AbcPlayer) else entity.move
            )

        # --- 3. Validation : coût <= points de mouvement, case marchable et libre ---
        # un monstre mort reste sur la carte jusqu'à la fin du tour, un joueur mort jusqu'au
        # niveau suivant (spectateur) : ils ne bloquent plus
        occupied = any(
            other.posx == new_x and other.posy == new_y and other.hp > 0 for other in map.monsters
        ) or any(other.posx == new_x and other.posy == new_y and other.hp > 0 for other in map.players)

        return (
            distance <= available_move and tiles[new_y][new_x].walkable and not occupied
        )

    @staticmethod
    def reachable_tiles(entity: AbcEntity, map: Map) -> dict[tuple[int, int], int]:
        """
        Find the tiles the entity can move to now, with the cost of the cheapest path to each one.
        The path goes around the walls (a diagonal step may cut the corner of a wall)
        and can't go through another live monster or player.

        Args:
            entity (AbcEntity): The player or the monster who moves: a player has the move points
                of this turn (move_total), a monster its move.
            map (Map): The map on which the entity is.

        Returns:
            dict[tuple[int, int], int]: The cost of each (x, y) tile reachable with the move points
                of the entity, without the tile where it stands.
        """
        move_points = entity.move_total if isinstance(entity, AbcPlayer) else entity.move
        costs = VerifManager.paths_from(entity.posx, entity.posy, map, VerifManager.occupied_tiles(entity, map))
        return {tile: cost for tile, cost in costs.items() if 0 < cost <= move_points}

    @staticmethod
    def occupied_tiles(entity: AbcEntity, map: Map) -> set[tuple[int, int]]:
        """
        Find the tiles the entity can't cross nor stop on: the ones of the other live entities.
        A dead monster stays on the map until the end of the turn, but doesn't take its tile.

        Args:
            entity (AbcEntity): The entity that moves (its own tile is free for it).
            map (Map): The map on which the entities are.

        Returns:
            set[tuple[int, int]]: The (x, y) tiles taken by another live monster or player.
        """
        return {
            (monster.posx, monster.posy) for monster in map.monsters if monster is not entity and monster.hp > 0
        } | {(other.posx, other.posy) for other in map.players if other is not entity and other.hp > 0}

    @staticmethod
    def paths_from(
        start_x: int, start_y: int, map: Map, blocked: set[tuple[int, int]] | None = None
    ) -> dict[tuple[int, int], int]:
        """
        Find the cost of the cheapest path from a tile to every tile it can reach, without move limit.

        Args:
            start_x (int): The x position of the start.
            start_y (int): The y position of the start.
            map (Map): The map on which to compute the paths.
            blocked (set[tuple[int, int]] | None): Tiles that can't be crossed nor reached
                (the ones taken by other entities, see occupied_tiles), None for none.

        Returns:
            dict[tuple[int, int], int]: The minimal cost to reach each (x, y) tile, the start included (0).
        """
        return VerifManager._get_shortest_paths(start_x, start_y, map, blocked)

    @staticmethod
    def _get_shortest_paths(
        start_x: int, start_y: int, map: Map, blocked: set[tuple[int, int]] | None = None
    ) -> dict[tuple[int, int], int]:
        """
        Compute the minimal move cost from (start_x, start_y) to every reachable tile
        of the map, using the Dijkstra algorithm.
        Move costs: Orthogonal = 2, Diagonal = 3.
        It acts as the "GPS" of the legs: it finds the cheapest path, going around the
        non walkable tiles.

        Args:
            start_x (int): The x position of the start.
            start_y (int): The y position of the start.
            map (Map): The map on which to compute the paths.
            blocked (set[tuple[int, int]] | None): Walkable tiles that can't be crossed nor reached
                (the tiles taken by other entities), None for none.

        Returns:
            dict[tuple[int, int], int]: The minimal cost to reach each (x, y) tile.
        """
        # --- 1. Initialisation de la carte et des structures Dijkstra ---
        walkable = map.grid.walkable_map
        width, height = len(walkable[0]), len(walkable)

        # File de priorité (heapq) : éléments sous la forme (coût_cumulé, x, y)
        pq: list[tuple[int, int, int]] = [(0, start_x, start_y)]

        # Dictionnaire associant chaque coordonnée (x, y) à son coût minimal
        distances: dict[tuple[int, int], int] = {(start_x, start_y): 0}

        # --- 2. Définition des 8 directions et de leurs coûts respectifs ---
        directions = [
            (0, 1, 2),
            (0, -1, 2),
            (1, 0, 2),
            (-1, 0, 2),  # Direction Orthogonale (coût 2)
            (1, 1, 3),
            (1, -1, 3),
            (-1, 1, 3),
            (-1, -1, 3),  # Direction Diagonale (coût 3)
        ]

        # --- 3. Exploration Dijkstra ---
        while pq:
            current_cost, x, y = heapq.heappop(pq)

            # Ignore si un chemin plus court vers (x, y) a déjà été traité
            if current_cost > distances.get((x, y), float("inf")):
                continue

            # Évaluation des 8 cases voisines
            for dx, dy, move_cost in directions:
                nx, ny = x + dx, y + dy

                # Contrôle que le voisin est dans la carte et traversable
                if (
                    0 <= nx < width
                    and 0 <= ny < height
                    and walkable[ny][nx]
                    and (blocked is None or (nx, ny) not in blocked)
                ):
                    new_cost = current_cost + move_cost

                    # Mise à jour si un chemin plus économique est découvert
                    if new_cost < distances.get((nx, ny), float("inf")):
                        distances[(nx, ny)] = new_cost
                        heapq.heappush(pq, (new_cost, nx, ny))

        return distances

    @staticmethod
    def optimal_travel(
        start_x: int, start_y: int, target_x: int, target_y: int, map: Map
    ) -> int | float:
        """
        Compute the minimal move cost from (start_x, start_y) to (target_x, target_y)
        using the Dijkstra algorithm.
        Move costs: Orthogonal = 2, Diagonal = 3.
        It acts as the "GPS" of the legs: it finds the cheapest path, going around the
        non walkable tiles.

        Args:
            start_x (int): The x position of the start.
            start_y (int): The y position of the start.
            target_x (int): The x position of the target.
            target_y (int): The y position of the target.
            map (Map): The map on which to compute the paths.

        Returns:
            int | float: The minimal cost to reach (target_x, target_y), or float('inf') if unreachable.
        """
        shortest_paths = VerifManager._free_paths(start_x, start_y, map)
        return shortest_paths.get((target_x, target_y), float("inf"))

    @staticmethod
    def _free_paths(start_x: int, start_y: int, map: Map) -> dict[tuple[int, int], int]:
        """
        The paths from a tile without any blocked tile: they only depend on the grid, which keeps them.
        The result is shared: it must not be changed.
        """
        paths = map.grid.free_paths
        known = paths.get((start_x, start_y))
        if known is None:
            known = VerifManager._get_shortest_paths(start_x, start_y, map)
            paths[(start_x, start_y)] = known
        return known

    @staticmethod
    def more_close_player(entity: AbcEntity, map: Map) -> int:
        """
        Find the index of the player closest to the entity, by real move cost (Dijkstra).
        In range or not: it is the target to walk toward.
        In case of a tie, the player in direct line of sight has the priority.
        It acts as the "tactical brain" of the entity: it reads the GPS to target the easiest prey,
        and uses the line of sight to break ties.

        Args:
            entity (AbcEntity): The entity that looks for a target.
            map (Map): The map on which the entities are.

        Returns:
            int: The index of the player in map.players, or -1 if no player is reachable.
        """
        alive = [index for index, player in enumerate(map.players) if player.hp > 0]
        return VerifManager._closest_player_among(entity, map, alive)

    @staticmethod
    def more_close_attackable_player(entity: AbcEntity, map: Map) -> int:
        """
        Find the index of the closest player that the entity can hit right now
        (alive, in range and in line of sight), by real move cost (Dijkstra).
        A closer player hidden behind a wall does not prevent hitting another one.

        Args:
            entity (AbcEntity): The attacking entity.
            map (Map): The map on which the entities are.

        Returns:
            int: The index of the player in map.players, or -1 if no player can be hit.
        """
        attackable = [
            index for index, player in enumerate(map.players)
            if player.hp > 0 and VerifManager.is_in_range(entity, player, map)
        ]
        return VerifManager._closest_player_among(entity, map, attackable)

    @staticmethod
    def _closest_player_among(entity: AbcEntity, map: Map, candidates: list[int]) -> int:
        """
        Find, among the given player indexes, the one closest to the entity by move cost.
        In case of a tie, the player in direct line of sight has the priority.

        Args:
            entity (AbcEntity): The entity that looks for a target.
            map (Map): The map on which the entities are.
            candidates (list[int]): The indexes in map.players that can be chosen.

        Returns:
            int: The index of the chosen player, or -1 if no candidate is reachable.
        """
        # --- 1. Génération de la carte globale des coûts de trajet depuis l'entité ---
        path_costs = VerifManager._free_paths(entity.posx, entity.posy, map)

        closest_index = -1
        min_cost = float("inf")
        has_los_priority = False

        # --- 2. Évaluation comparative de chaque joueur candidat ---
        for index in candidates:
            player = map.players[index]
            player_pos = (player.posx, player.posy)

            # un joueur muré (hors du chemin du monstre) ne peut pas être ciblé
            if player_pos not in path_costs:
                continue
            cost = path_costs[player_pos]
            los = VerifManager.has_line_of_sight(entity, player, map)

            # Sélection : coût plus faible OU égalité de coût avec avantage ligne de mire
            if cost < min_cost or (cost == min_cost and los and not has_los_priority):
                min_cost = cost
                closest_index = index
                has_los_priority = los

        return closest_index
