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
        more_close_player(entity: AbcEntity, map: Map) -> int:
            Find the index of the player closest to the entity.
    """

    @staticmethod
    def has_line_of_sight(entity1: AbcEntity, entity2: AbcEntity, map: Map) -> bool:
        """
        Check if there is a direct line of sight (without wall or obstacle) between two entities.
        It uses the Bresenham line algorithm on the grid.
        It acts as the "eyes" of the monster: a direct line that checks if the sight is blocked by an obstacle.

        Args:
            entity1 (AbcEntity): The entity that looks.
            entity2 (AbcEntity): The entity that is looked at.
            map (Map): The map on which the entities are.

        Returns:
            bool: True if the line of sight is clear, False otherwise.
        """
        # --- 1. Récupération de la grille et des coordonnées de départ/arrivée ---
        tiles = map.grid.tiles
        x1, y1 = entity1.posx, entity1.posy
        x2, y2 = entity2.posx, entity2.posy

        # Calcul des deltas absolus
        delta_x = abs(x2 - x1)
        delta_y = abs(y2 - y1)

        # --- 2. Initialisation des variables de parcours de Bresenham ---
        current_x, current_y = x1, y1
        error = delta_x - delta_y
        
        # Sens du déplacement (+1 ou -1) sur l'axe X et Y
        step_x = 1 if x1 < x2 else -1
        step_y = 1 if y1 < y2 else -1

        # --- 3. Traçage du rayon case par case ---
        while True:
            # Si la case actuelle n'est pas traversable (ex: mur), le rayon est bloqué
            if not tiles[current_y][current_x].walkable:
                return False
            
            # Si le rayon atteint la cible sans encombre, la vue est dégagée
            if (current_x, current_y) == (x2, y2):
                return True

            # Ajustement de l'accumulateur d'erreur pour déterminer la prochaine case
            double_error = 2 * error
            if double_error > -delta_y:
                error -= delta_y
                current_x += step_x
            if double_error < delta_x:
                error += delta_x
                current_y += step_y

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
        if distance > entity1.range:
            return False

        # --- 3. Vérification de l'absence d'obstacles sur le trajet ---
        return VerifManager.has_line_of_sight(entity1, entity2, map)

    @staticmethod
    def is_valid_movement(entity: AbcEntity, new_x: int, new_y: int, map: Map) -> bool:
        """
        Check if an entity is allowed to move to the tile (new_x, new_y).
        The tile must be in the grid, in the move range, walkable and free.

        Args:
            entity (AbcEntity): The entity that wants to move.
            new_x (int): The x position of the destination.
            new_y (int): The y position of the destination.
            map (Map): The map on which the entity is.

        Returns:
            bool: True if the move is valid, False otherwise.
        """
        tiles = map.grid.tiles

        # --- 1. Sécurité : Vérification du respect des limites de la grille ---
        if not (0 <= new_x < len(tiles[0]) and 0 <= new_y < len(tiles)):
            return False

        # --- 2. Calcul du coût de déplacement vers la cible ---
        delta_x = abs(new_x - entity.posx)
        delta_y = abs(new_y - entity.posy)
        distance = min(delta_x, delta_y) * 3 + abs(delta_x - delta_y) * 2
        available_move = (
            entity.move_total if isinstance(entity, AbcPlayer) else entity.move
        )

        # --- 3. Validation : coût <= points de mouvement, case marchable et libre ---
        occupied = any(
            other.posx == new_x
            and other.posy == new_y
            for other in map.monsters
        ) or any(
            other.posx == new_x
            and other.posy == new_y
            for other in map.players
        )

        return (
            distance <= available_move
            and tiles[new_y][new_x].walkable
            and not occupied
        )

    @staticmethod
    def _get_shortest_paths(start_x: int, start_y: int, map: Map) -> dict[tuple[int, int], int]:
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

        Returns:
            dict[tuple[int, int], int]: The minimal cost to reach each (x, y) tile.
        """
        # --- 1. Initialisation de la carte et des structures Dijkstra ---
        tiles = map.grid.tiles
        width, height = len(tiles[0]), len(tiles)

        # File de priorité (heapq) : éléments sous la forme (coût_cumulé, x, y)
        pq: list[tuple[int, int, int]] = [(0, start_x, start_y)]
        
        # Dictionnaire associant chaque coordonnée (x, y) à son coût minimal
        distances: dict[tuple[int, int], int] = {(start_x, start_y): 0}

        # --- 2. Définition des 8 directions et de leurs coûts respectifs ---
        directions = [
            (0, 1, 2), (0, -1, 2), (1, 0, 2), (-1, 0, 2),     # Direction Orthogonale (coût 2)
            (1, 1, 3), (1, -1, 3), (-1, 1, 3), (-1, -1, 3)      # Direction Diagonale (coût 3)
        ]

        # --- 3. Exploration Dijkstra ---
        while pq:
            current_cost, x, y = heapq.heappop(pq)

            # Ignore si un chemin plus court vers (x, y) a déjà été traité
            if current_cost > distances.get((x, y), float('inf')):
                continue

            # Évaluation des 8 cases voisines
            for dx, dy, move_cost in directions:
                nx, ny = x + dx, y + dy

                # Contrôle que le voisin est dans la carte et traversable
                if 0 <= nx < width and 0 <= ny < height and tiles[ny][nx].walkable:
                    new_cost = current_cost + move_cost
                        
                    # Mise à jour si un chemin plus économique est découvert
                    if new_cost < distances.get((nx, ny), float('inf')):
                        distances[(nx, ny)] = new_cost
                        heapq.heappush(pq, (new_cost, nx, ny))

        return distances

    @staticmethod
    def more_close_player(entity: AbcEntity, map: Map) -> int:
        """
        Find the index of the player closest to the entity, by real move cost (Dijkstra).
        In case of a tie, the player in direct line of sight has the priority.
        It acts as the "tactical brain" of the entity: it reads the GPS to target the easiest prey,
        and uses the line of sight to break ties.

        Args:
            entity (AbcEntity): The entity that looks for a target.
            map (Map): The map on which the entities are.

        Returns:
            int: The index of the player in map.players, or -1 if no player is reachable.
        """
        # --- 1. Garde de sécurité : Liste de joueurs vide ---
        #on aura jamais 0 player 
        
        # --- 2. Génération de la carte globale des coûts de trajet depuis l'entité ---
        path_costs = VerifManager._get_shortest_paths(entity.posx, entity.posy, map)

        closest_index = -1
        min_cost = float('inf')
        has_los_priority = False

        # --- 3. Évaluation comparative de chaque joueur présent ---
        for index, player in enumerate(map.players):
            # cas où le joueur n'a plus de hp
            if player.hp <= 0:
                continue

            player_pos = (player.posx, player.posy)

            #le coût est celui du player i, puis voir si y a pas de mur niveau de la visé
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