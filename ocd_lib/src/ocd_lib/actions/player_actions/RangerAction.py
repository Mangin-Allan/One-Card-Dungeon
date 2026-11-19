from ctypes import ArgumentError

from ocd_lib.actions.errors.SkillNotAvailable import SkillNotAvailable
from ocd_lib.actions.interfaces.ISkillAction import ISkillAction
from ocd_lib.models.board.Map import Map


class RangerAction(ISkillAction):
    """
    The skill of the ranger: add one die to the range instead of the move, once per level.
    The move then gets no die: the dice are assigned with AssignDiceAction(player, None, attack, defense).

    Attributes:
        player (int): The index of the ranger on the map.
        energy_dice_index (int): The index of the die added to the range.

    Methods:
        execute(self, map: Map) -> None:
            Add the die to the range of the ranger.
    """
    def __init__(self, player: int, energy_dice_index: int = 0) -> None:
        """
        Create the skill action of a ranger.

        Args:
            player (int): The index of the ranger on the map.
            energy_dice_index (int): The index of the die added to the range.

        Raises:
            ArgumentError: If the index is outside the range 0 to 2.
        """
        if energy_dice_index < 0 or energy_dice_index > 2:
            raise ArgumentError("Index for range should be betwin 0 and 2")

        super().__init__(player)
        self.energy_dice_index = energy_dice_index

    def execute(self, map: Map) -> None:
        """
        Add the die to the range of the ranger.

        Args:
            map (Map): The map on which to apply the modifications.

        Raises:
            SkillNotAvailable: If the skill was already used this level.
        """
        player = map.players[self.player]
        if not player.skill_available:
            raise SkillNotAvailable(self.player)

        player.range_total = player.range + player.dices[self.energy_dice_index]
        player.skill_available = False
