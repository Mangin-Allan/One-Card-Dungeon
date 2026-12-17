from random import randint

from ocd_lib.actions.errors.NotAtOneHp import NotAtOneHp
from ocd_lib.actions.errors.SkillNotAvailable import SkillNotAvailable
from ocd_lib.actions.interfaces.ISkillAction import ISkillAction
from ocd_lib.models.board.Map import Map


class BarbarianAction(ISkillAction):
    """
    The skill of the barbarian: at exactly 1 HP, roll the three dice again, once per turn.

    Attributes:
        player (int): The index of the barbarian on the map.

    Methods:
        execute(self, map: Map) -> None:
            Roll the dice of the barbarian again.
    """
    def __init__(self, player: int) -> None:
        """
        Create the skill action of a barbarian.

        Args:
            player (int): The index of the barbarian on the map.
        """
        super().__init__(player)

    def execute(self, map: Map) -> None:
        """
        Roll the dice of the barbarian again.

        Args:
            map (Map): The map on which to apply the modifications.

        Raises:
            NotAtOneHp: If the barbarian does not have exactly 1 HP.
            SkillNotAvailable: If the skill was already used this turn.
        """
        player = map.players[self.player]
        if player.hp != 1:
            raise NotAtOneHp(self.player)
        if not player.skill_available:
            raise SkillNotAvailable(self.player)

        player.dices = (randint(1, 6), randint(1, 6), randint(1, 6))
        player.skill_available = False
