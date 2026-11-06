from collections.abc import Callable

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
        failed (Callable[[str],None]): A function called when the execution failed.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """

    def __init__(self, player: int, monster: int, failed: Callable[[str],None]):
        """
        Create an action that will verify is the request is valid, then make the player attack the monster.

        Args:
            player (int): The index of the player to move.
            monster (int): The targeted monster.
            failed (Callable[[str],None]): A function called when the execution failed.
        """
        self.player = player
        self.monster = monster
        self.failed = failed

    def execute(self, map: Map) -> None:
        """
        Apply the modification to the map.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        if self.player < 0 or self.player > len(map.players):
            self.failed("Player not in list")
            return
        if self.monster < 0 or self.monster > len(map.monsters):
            self.failed("Monster not in list")
            return
        
        player = map.players[self.player]
        monster = map.monsters[self.monster]

        if player.hp <= 0:
            self.failed("Player is not alive anymore")
            return

        if not VerifManager.is_in_range(player,monster,map):
            self.failed("Not in range")
            return
        
        if player.attack_total < monster.defense:
            self.failed("Not enough attack")
            return
        
        MonsterManager().takeDamage(monster.defense,monster.defense,monster)
        player.attack_total -= monster.defense
        

        
