from random import randint

from ocd_lib.actions.errors.SkillNotAvailable import SkillNotAvailable
from ocd_lib.actions.interfaces.ISkillAction import ISkillAction
from ocd_lib.models.board.Map import Map


class WitchAction(ISkillAction):
    """
    The skill of the witch: roll the three dice again, once per level.

    Attributes:
        player (int): The index of the witch on the map.

    Methods:
        execute(self, map: Map) -> None:
            Roll the dice of the witch again.
    """
    def __init__(self, player: int) -> None:
        """
        Create the skill action of a witch.

        Args:
            player (int): The index of the witch on the map.
        """
        super().__init__(player)

    def execute(self, map: Map) -> None:
        """
        Roll the dice of the witch again.

        Args:
            map (Map): The map on which to apply the modifications.

        Raises:
            SkillNotAvailable: If the skill was already used this level.
        """
        player = map.players[self.player]
        if not player.skill_available:
            raise SkillNotAvailable(self.player)

        player.dices = (randint(1, 6), randint(1, 6), randint(1, 6))
        player.skill_available = False
