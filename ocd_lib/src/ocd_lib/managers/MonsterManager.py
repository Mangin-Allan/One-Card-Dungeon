from ocd_lib.managers.AbcEntityManager import EntityManager
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Map import Map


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
        Move the monsters on the map toward the closest player.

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

            # 2. Si le monstre est déjà à portée d'attaque et en ligne de vue, il ne bouge pas
            if VerifManager.is_in_range(monster, target_player, map_actuelle):
                continue

            # 3. Déplacement pas à pas selon les points de mouvement disponibles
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
