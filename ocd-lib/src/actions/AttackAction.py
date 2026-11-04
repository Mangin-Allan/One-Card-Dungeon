from interfaces.IAction import IAction
from managers.MonsterManager import MonsterManager
from managers.VerifManager import VerifManager
from models.board.Map import Map


class AttackAction(IAction):
    """
    Make a player attack a monster

    Attributes:
        player (int): The index of the player which will perform the attack.
        monster (int): The targeted monster.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """

    def __init__(self, player: int, monster: int):
        """
        Create an action that will verify is the request is valid, then make the player attack the monster.

        Args:
            player (int): The index of the player to move.
            monster (int): The targeted monster.
        """
        self.player = player
        self.monster = monster

    def execute(self, map: Map) -> None:
        """
        Apply the modification to the map.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        player = map.players[self.player]
        monster = map.monsters[self.monster]

        if not VerifManager.is_in_range(player,monster,map):
            return
        
        if player.attack_total < monster.defense:
            return
        
        MonsterManager().takeDamage(monster.defense,monster.defense,monster)
        player.attack_total -= monster.defense
        

        
