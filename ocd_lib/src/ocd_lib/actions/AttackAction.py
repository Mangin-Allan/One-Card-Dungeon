from ocd_lib.actions.errors.MonsterNotAlive import MonsterNotAlive
from ocd_lib.actions.errors.MonsterNotExiste import MonsterNotExiste
from ocd_lib.actions.errors.NotEnoughAttack import NotEnoughAttack
from ocd_lib.actions.errors.NotInRange import NotInRange
from ocd_lib.actions.errors.PlayerNotAlive import PlayerNotAlive
from ocd_lib.actions.errors.PlayerNotExiste import PlayerNotExiste
from ocd_lib.actions.interfaces.IPlayerAction import IPlayerAction
from ocd_lib.actions.interfaces.IReversibleAction import IReversibleAction
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Map import Map


class AttackAction(IPlayerAction, IReversibleAction):
    """
    Make a player attack a monster.
    This action can be reversed.

    Attributes:
        player (int): The index of the player which will perform the attack.
        monster (int): The targeted monster.
        
    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.
        reverse(self, map: Map) -> None:
            Reverse the action.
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

        Raises:
            PlayerNotExiste: If the selected player dosn't existe.
            MonsterNotExiste: If the selected monster dosn't existe.
            PlayerNotAlive: If the player is not alive anymore.
            MonsterNotAlive: If the monster is not alive anymore.
            NotInRange: If the monster is not in the player's range.
            NotEnoughAttack: If the player dosn't have enought attack remaining.
        """
        if self.player < 0 or self.player >= len(map.players):
            raise PlayerNotExiste(self.player)
        if self.monster < 0 or self.monster >= len(map.monsters):
            raise MonsterNotExiste(self.monster)

        player = map.players[self.player]
        monster = map.monsters[self.monster]

        if player.hp <= 0:
            raise PlayerNotAlive(self.player)

        if monster.hp <= 0:
            raise MonsterNotAlive(self.monster)

        if not VerifManager.is_in_range(player, monster, map):
            raise NotInRange(self.monster)

        if player.attack_total < monster.defense:
            raise NotEnoughAttack(self.player, monster.defense)

        MonsterManager().takeDamage(monster.defense, monster.defense, monster)
        player.attack_total -= monster.defense

    def reverse(self, map: Map) -> None:
        """
        Reverse the action.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        player = map.players[self.player]
        monster = map.monsters[self.monster]

        player.attack_total += monster.defense
        MonsterManager().undo_dammage(monster.defense, monster.defense, monster)

        
