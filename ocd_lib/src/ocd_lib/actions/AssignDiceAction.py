from ctypes import ArgumentError

from ocd_lib.actions.interfaces.IAssignDiceAction import IAssignDiceAction
from ocd_lib.models.board.Map import Map


class AssignDiceAction(IAssignDiceAction):
    """
    Assign the player's dice to movement, attack, and defense.

    Attributes:
        player (int): The index of the player whose dice are assigned.
        move_dice_index (int | None): The index of the die assigned to movement, None for no die.
        attack_dice_index (int | None): The index of the die assigned to attack, None for no die.
        defense_dice_index (int): The index of the die assigned to defense.

    Methods:
        execute(self, map: Map) -> None:
            Apply the dice assignments to the player on the map.
    """

    def __init__(self, player: int, move_dice_index: int | None, attack_dice_index: int | None, defense_dice_index: int):
        """
        Create an action that assigns each die to a different player stat.
        One stat (move or attack) can get no die, when a skill already used it (the ranger's skill).

        Args:
            player (int): The index of the player whose dice are assigned.
            move_dice_index (int | None): The index of the die assigned to movement, None for no die.
            attack_dice_index (int | None): The index of the die assigned to attack, None for no die.
            defense_dice_index (int): The index of the die assigned to defense.

        Raises:
            ArgumentError: If an index is outside the range 0 to 2, if
                multiple stats use the same die or if more than one stat gets no die.
        """
        indexes = (move_dice_index, attack_dice_index, defense_dice_index)
        for index in indexes:
            if index is not None and (index < 0 or index > 2):
                raise ArgumentError("Dice indexes should be between 0 and 2")

        # Two None would also be seen as the same index
        if len(set(indexes)) != 3:
            raise ArgumentError("Can't have multiple time the same index")

        super().__init__()
        self.player = player
        self.move_dice_index = move_dice_index
        self.attack_dice_index = attack_dice_index
        self.defense_dice_index = defense_dice_index

    def execute(self, map: Map) -> None:
        """
        Apply the dice assignments to the player on the map.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        player = map.players[self.player]

        player.move_total = player.move + self._die(player.dices, self.move_dice_index)
        player.attack_total = player.attack + self._die(player.dices, self.attack_dice_index)
        player.defense_total = player.defense + player.dices[self.defense_dice_index]

    @staticmethod
    def _die(dices: tuple[int, int, int], index: int | None) -> int:
        """The value of a die, 0 when the stat gets no die."""
        return 0 if index is None else dices[index]