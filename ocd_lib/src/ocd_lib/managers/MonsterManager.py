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
        Move the monsters on the map.
        Not implemented yet.

        Args:
            map_actuelle (Map): The map containing the monsters to move.
        """
        for monster in map_actuelle.monsters:
            id_target_player = VerifManager.more_close_player(monster, map_actuelle)
            


                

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