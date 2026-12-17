from ocd_lib.managers.AbcEntityManager import EntityManager
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


class MonsterManager(EntityManager):
    """
    The manager that handles the actions of the monsters.

    Attributes:
        None

    Methods:
        move(self, map_actuelle: Map) -> None:
            Move the monsters on the map.
        attaque(self, map_actuelle: Map) -> list[int]:
            Compute the damage dealt by the monsters to each player.
    """

    def move(self, map_actuelle: Map) -> None:
        """
        Move each monster to hit the closest player from as far as it can.

        A monster that can reach a tile from where it hits the player goes to the one farthest
        from the player, within its range: it keeps its distance, and steps back when the player
        comes close. Otherwise, it walks toward the player.

        Args:
            map_actuelle (Map): The map containing the monsters to move.
        """
        for monster in map_actuelle.monsters:
            # Un monstre mort ne se déplace pas
            if monster.hp <= 0:
                continue

            # 1. On identifie le joueur le plus proche
            id_target_player = VerifManager.more_close_player(monster, map_actuelle)
            if id_target_player == -1:
                continue

            target_player = map_actuelle.players[id_target_player]

            # 2. S'il peut atteindre une case d'où il touche le joueur, il y va : la plus éloignée
            #    du joueur (sa portée, si possible). Un joueur qui s'approche le fait donc reculer.
            spot = self._firing_spot(monster, target_player, map_actuelle)
            if spot is not None:
                monster.posx, monster.posy = spot
                continue

            # 3. Sinon il va vers la case de tir libre la plus proche, en contournant les autres
            #    monstres : derrière un monstre collé au joueur, il ne pourrait pas frapper.
            spot = self._step_toward_firing_spot(monster, target_player, map_actuelle)
            if spot is not None:
                monster.posx, monster.posy = spot
                continue

            # 4. Aucune case de tir accessible : il s'approche, pas à pas, selon ses points de mouvement
            remaining_move = monster.move

            directions = [
                (0, 1, 2),
                (0, -1, 2),
                (1, 0, 2),
                (-1, 0, 2),
                (1, 1, 3),
                (1, -1, 3),
                (-1, 1, 3),
                (-1, -1, 3),
            ]

            while remaining_move >= 2:
                best_step = None
                best_cost = VerifManager.optimal_travel(
                    monster.posx,
                    monster.posy,
                    target_player.posx,
                    target_player.posy,
                    map_actuelle,
                )
                best_has_los = VerifManager.has_line_of_sight(
                    monster, target_player, map_actuelle
                )

                for dx, dy, step_cost in directions:
                    if step_cost > remaining_move:
                        continue

                    nx = monster.posx + dx
                    ny = monster.posy + dy

                    if not VerifManager.is_valid_movement(
                        monster, nx, ny, map_actuelle, max_distance=step_cost
                    ):
                        continue

                    cost_to_target = VerifManager.optimal_travel(
                        nx, ny, target_player.posx, target_player.posy, map_actuelle
                    )

                    if cost_to_target > best_cost:
                        continue

                    old_x, old_y = monster.posx, monster.posy
                    monster.posx, monster.posy = nx, ny
                    los = VerifManager.has_line_of_sight(
                        monster, target_player, map_actuelle
                    )
                    monster.posx, monster.posy = old_x, old_y

                    if cost_to_target < best_cost or (
                        cost_to_target == best_cost and los and not best_has_los
                    ):
                        best_cost = cost_to_target
                        best_has_los = los
                        best_step = (nx, ny, step_cost)

                if best_step is None:
                    break

                nx, ny, step_cost = best_step
                monster.posx = nx
                monster.posy = ny
                remaining_move -= step_cost

                if VerifManager.is_in_range(monster, target_player, map_actuelle):
                    break

    @staticmethod
    def _firing_tiles(
        monster: AbcEntity, target: AbcPlayer, map_actuelle: Map, tiles: dict[tuple[int, int], int]
    ) -> list[tuple[int, int]]:
        """The tiles, among `tiles`, from where the monster would hit the target (range and line of sight)."""
        start = (monster.posx, monster.posy)
        firing: list[tuple[int, int]] = []
        for x, y in tiles:
            monster.posx, monster.posy = x, y
            if VerifManager.is_in_range(monster, target, map_actuelle):
                firing.append((x, y))
        monster.posx, monster.posy = start
        return firing

    @staticmethod
    def _firing_spot(monster: AbcEntity, target: AbcPlayer, map_actuelle: Map) -> tuple[int, int] | None:
        """
        Find the tile where the monster should end its move to hit the target.

        Among the tiles the monster can reach (its own included), the ones from where it hits the
        target (range and line of sight); the farthest from the target wins, then the cheapest to
        reach (a monster already well placed stays).

        Args:
            monster (AbcEntity): The monster that moves.
            target (AbcPlayer): The player it wants to hit.
            map_actuelle (Map): The map on which they are.

        Returns:
            tuple[int, int] | None: The (x, y) tile, or None if no reachable tile hits the target.
        """
        tiles = {(monster.posx, monster.posy): 0} | VerifManager.reachable_tiles(monster, map_actuelle)
        firing = MonsterManager._firing_tiles(monster, target, map_actuelle, tiles)
        if not firing:
            return None

        def distance(tile: tuple[int, int]) -> int:
            # même distance que la portée : 2 par pas droit, 3 par pas en diagonale
            dx, dy = abs(target.posx - tile[0]), abs(target.posy - tile[1])
            return min(dx, dy) * 3 + abs(dx - dy) * 2

        return max(firing, key=lambda tile: (distance(tile), -tiles[tile]))

    @staticmethod
    def _step_toward_firing_spot(monster: AbcEntity, target: AbcPlayer, map_actuelle: Map) -> tuple[int, int] | None:
        """
        Find the tile where the monster should end its move to get closer to a tile from where
        it hits the target, when none can be reached this turn.

        The goal is the free firing tile (range and line of sight) the cheapest to reach, going
        around the walls and the other entities; the monster goes as far as it can on the way.

        Args:
            monster (AbcEntity): The monster that moves.
            target (AbcPlayer): The player it wants to hit.
            map_actuelle (Map): The map on which they are.

        Returns:
            tuple[int, int] | None: The (x, y) tile, or None if no firing tile can be reached at all.
        """
        blocked = VerifManager.occupied_tiles(monster, map_actuelle)
        costs = VerifManager.paths_from(monster.posx, monster.posy, map_actuelle, blocked)
        firing = MonsterManager._firing_tiles(monster, target, map_actuelle, costs)
        if not firing:
            return None
        goal = min(firing, key=lambda tile: costs[tile])
        to_goal = VerifManager.paths_from(goal[0], goal[1], map_actuelle, blocked)
        reachable = {tile: cost for tile, cost in costs.items() if cost <= monster.move}
        return min(reachable, key=lambda tile: (to_goal.get(tile, float("inf")), reachable[tile]))

    def attaque(self, map_actuelle: Map) -> list[int]:
        """
        Compute the attack received by each player from all the monsters.
        Each monster targets the closest player it can hit.
        The attacks of the monsters on the same player are summed: the defense of the player
        is applied only once, on this sum (see StateMonster). Ex: 4 + 4 against 5 defense -> 1 damage.

        Args:
            map_actuelle (Map): The map containing the monsters and the players.

        Returns:
            list[int]: The summed attack (before defense) for each player, indexed like map.players. Ex: [8, 0]
        """
        # On initialise une liste de dégâts à 0 pour chaque joueur.
        # S'il y a 2 joueurs, cela crée [0, 0].
        degats_par_joueur = [0] * len(map_actuelle.players)

        for monstre in map_actuelle.monsters:
            # un monstre mort n'attaque pas
            if monstre.hp <= 0:
                continue

            # 1. On identifie le joueur le plus proche que le monstre peut toucher (à portée ET en ligne de mire).
            # Un joueur plus proche mais caché derrière un mur ne doit pas empêcher d'attaquer l'autre.
            id_joueur_cible = VerifManager.more_close_attackable_player(monstre, map_actuelle)
            # aucun joueur vivant touchable : rien à attaquer
            if id_joueur_cible == -1:
                continue

            # 2. On ajoute l'attaque brute du monstre au total du joueur ciblé.
            # La défense n'est PAS appliquée ici : deux attaques de 4 contre 5 de défense
            # doivent faire (4 + 4) // 5 = 1, et pas 4 // 5 + 4 // 5 = 0.
            degats_par_joueur[id_joueur_cible] += monstre.attack
        # 3. Puis on retourne la liste (attaques sommées, défense appliquée dans StateMonster)
        return degats_par_joueur
