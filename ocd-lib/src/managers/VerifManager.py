import heapq
from pydantic import BaseModel
from models.board.Map import Map
from models.entities.AbcEntity import AbcEntity


class VerifManager(BaseModel):
    """
    Gestionnaire des vérifications géométriques et de trajectoires.
    Incorpore la ligne de mire (Bresenham), la portée d'attaque, la validité
    des déplacements et le ciblage intelligent par plus court chemin (Dijkstra).
    """

    def has_line_of_sight(self, entity1: AbcEntity, entity2: AbcEntity, map: Map) -> bool:
        """
        Vérifie s'il existe une ligne de vue directe (sans mur ni obstacle) entre deux entités.
        Utilise l'algorithme de tracé de ligne de Bresenham sur la grille.
        La ligne de mire (has_line_of_sight) agit comme les "yeux" du monstre : 
        un tracé direct qui vérifie si le regard bute sur un obstacle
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
            if not tiles[current_x][current_y].walkable:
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

    def is_in_range(self, entity1: AbcEntity, entity2: AbcEntity, map: Map) -> bool:
        """
        Vérifie si entity2 est à la fois dans le rayon d'attaque de entity1 ET en ligne de vue.
        Coûts : 2 points pour un pas orthogonal, 3 points pour un pas diagonal.

        is_in_range agit comme son "bras" : elle vérifie si l'arme va assez loin physiquement, 
        et si le coup peut partir sans percuter un mur.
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
        return self.has_line_of_sight(entity1, entity2, map)

    def is_valid_movement(self, entity: AbcEntity, new_x: int, new_y: int, map: Map) -> bool:
        """
        Vérifie si une entité a le droit de se déplacer sur la case (new_x, new_y).
        Valide si la case est dans la grille, dans le rayon de déplacement et marchable.
        """
        tiles = map.grid.tiles

        # --- 1. Sécurité : Vérification du respect des limites de la grille ---
        if not (0 <= new_x < len(tiles) and 0 <= new_y < len(tiles[0])):
            return False

        # --- 2. Calcul du coût de déplacement vers la cible ---
        delta_x = abs(new_x - entity.posx)
        delta_y = abs(new_y - entity.posy)
        distance = min(delta_x, delta_y) * 3 + abs(delta_x - delta_y) * 2

        # --- 3. Validation : coût <= points de mouvement ET case marchable ---
        return distance <= entity.move and tiles[new_x][new_y].walkable

    def _get_shortest_paths(self, start_x: int, start_y: int, map: Map) -> dict[tuple[int, int], int]:
        """
        Calcule le coût réel minimal de déplacement depuis (start_x, start_y)
        vers toutes les cases traversables de la carte via l'algorithme de Dijkstra.
        Coûts de déplacement : Orthogonal = 2, Diagonal = 3.

        Dijkstra (_get_shortest_paths) est son "GPS" pour les jambes : 
        il trouve le trajet le plus économe en énergie, en contournant 
        consciencieusement les cases infranchissables grâce à .walkable
        """
        # --- 1. Initialisation de la carte et des structures Dijkstra ---
        tiles = map.grid.tiles
        width, height = len(tiles), len(tiles[0])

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
                if 0 <= nx < width and 0 <= ny < height:
                    if tiles[nx][ny].walkable:
                        new_cost = current_cost + move_cost
                        
                        # Mise à jour si un chemin plus économique est découvert
                        if new_cost < distances.get((nx, ny), float('inf')):
                            distances[(nx, ny)] = new_cost
                            heapq.heappush(pq, (new_cost, nx, ny))

        return distances

    def more_close_player(self, entity: AbcEntity, map: Map) -> int:
        """
        Trouve l'index (ID) du joueur le plus proche en coût réel de déplacement (Dijkstra).
        En cas d'égalité de coût, donne la priorité au joueur en ligne de vue directe.

        Returns:
            int: L'index du joueur dans map.players, ou -1 si aucun joueur n'est accessible.
        
        more_close_player est son "cerveau tactique" : il lit le GPS pour cibler la proie la plus facile 
        (la moins coûteuse en déplacements), en gardant la ligne de mire comme atout pour départager les cibles à distance égale.
        """
        # --- 1. Garde de sécurité : Liste de joueurs vide ---
        #on aura jamais 0 player 
        
        # --- 2. Génération de la carte globale des coûts de trajet depuis l'entité ---
        path_costs = self._get_shortest_paths(entity.posx, entity.posy, map)

        closest_index = -1
        min_cost = float('inf')
        has_los_priority = False

        # --- 3. Évaluation comparative de chaque joueur présent ---
        for index, player in enumerate(map.players):
            player_pos = (player.posx, player.posy)

            #le coût est celui du player i, puis voir si y a pas de mur niveau de la visé
            cost = path_costs[player_pos]
            los = self.has_line_of_sight(entity, player, map)

            # Sélection : coût plus faible OU égalité de coût avec avantage ligne de mire
            if cost < min_cost or (cost == min_cost and los and not has_los_priority):
                min_cost = cost
                closest_index = index
                has_los_priority = los

        return closest_index