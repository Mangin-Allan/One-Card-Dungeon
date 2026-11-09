from actions.errors.MonsterNotExiste import MonsterNotExiste
from actions.errors.NotEnoughAttack import NotEnoughAttack
from actions.errors.NotInRange import NotInRange
from actions.errors.PlayerNotAlive import PlayerNotAlive
from actions.errors.PlayerNotExiste import PlayerNotExiste
from interfaces.IAction import IAction
from managers.MonsterManager import MonsterManager
from managers.VerifManager import VerifManager
from models.board.Map import Map


class AttackAction(IAction):
    """
    Make a player attack a monster.

    Attributes:
        player (int): The index of the player which will perform the attack.
        monster (int): The targeted monster.
    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.
    """

    def __init__(
        self,
        player: int,
        monster: int,
    ):
        """
        Create an action that validates the request, then attacks the monster.

        Args:
            player (int): The index of the player performing the attack.
            monster (int): The targeted monster.
        """
        self.player = player
        self.monster = monster

    def execute(self, map: Map) -> None:
        """
        Apply the attack to the map or raise the first validation error.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        if self.player < 0 or self.player >= len(map.players):
            raise PlayerNotExiste(self.player)
        if self.monster < 0 or self.monster >= len(map.monsters):
            raise MonsterNotExiste(self.monster)

        player = map.players[self.player]
        monster = map.monsters[self.monster]

        if player.hp <= 0:
            raise PlayerNotAlive(self.player)

        if not VerifManager.is_in_range(player, monster, map):
            raise NotInRange(self.monster)

        if player.attack_total < monster.defense:
            raise NotEnoughAttack(self.player, monster.defense)

        MonsterManager().takeDamage(monster.defense, monster.defense, monster)
        player.attack_total -= monster.defense

        
