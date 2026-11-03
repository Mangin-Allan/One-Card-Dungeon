from managers.AbcEntityManager import EntityManager
from managers.VerifManager import VerifManager
from models.board.Map import Map


class MonsterManager(EntityManager):
    
    def __init__(self, verif_manager: VerifManager):
        self.verif_manager = verif_manager

    def move(self, map_actuelle: Map) -> None:
        pass

    def attaque(self, map_actuelle: Map) -> list[int]:
        """
        Évalue les attaques de tous les monstres vers les joueurs.
        Chaque monstre cible le joueur le plus proche de lui.
        
        :param map_actuelle: La map contenant les monstres et la liste des joueurs.
        :return: Une liste d'entiers représentant le total des dégâts accumulés
                 pour chaque joueur (selon son index). Ex: [2, 1]
        """
        # On initialise une liste de dégâts à 0 pour chaque joueur.
        # S'il y a 2 joueurs, cela crée [0, 0].
        degats_par_joueur = [0] * len(map_actuelle.players)

        for monstre in map_actuelle.monsters:
            
            # 1. La on identifie le joueur le plus proche du monstre selectionné, (random si les deux joueurs sont a la meme longueur)
            id_joueur_cible = self.verif_manager.more_close_player(monstre, map_actuelle)
            joueur_cible = map_actuelle.players[id_joueur_cible]
            
            # 2. la c'est le isrange de verifmanager pour voir si le monstre selectionné est a porté du joueur selectionné
            est_a_portee = self.verif_manager.is_in_range(
                monstre,
                joueur_cible, 
                map_actuelle
            )
            
            # 3. on calcule les degats du monstre pour le joueur selectionné, on regarde si c'est pas 0 car sinon pas besoin de faire un + 
            defense = joueur_cible.defenseTotal
            degats_potentiels = monstre.attack // defense
            
            # 4. Si tout est ok on ajoute les dégâts au compteur du joueur ciblé
            if est_a_portee and degats_potentiels > 0:
                degats_par_joueur[id_joueur_cible] += degats_potentiels
        # 5. Puis on retourne la liste
        return degats_par_joueur