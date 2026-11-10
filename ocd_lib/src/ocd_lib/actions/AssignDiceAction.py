from ctypes import ArgumentError

from ocd_lib.actions.Interfaces.IAssignDiceAction import IAssignDiceAction
from ocd_lib.models.board.Map import Map


class AssignDiceAction(IAssignDiceAction):
    """
    Assign the player's dice to movement, attack, and defense.

    Attributes:
        player (int): The index of the player whose dice are assigned.
        move_dice_index (int): The index of the die assigned to movement.
        attack_dice_index (int): The index of the die assigned to attack.
        defense_dice_index (int): The index of the die assigned to defense.

    Methods:
        execute(self, map: Map) -> None:
            Apply the dice assignments to the player on the map.
    """

    def __init__(self, player: int, move_dice_index: int, attack_dice_index: int, defense_dice_index: int):
        """
        Create an action that assigns each die to a different player stat.

        Args:
            player (int): The index of the player whose dice are assigned.
            move_dice_index (int): The index of the die assigned to movement.
            attack_dice_index (int): The index of the die assigned to attack.
            defense_dice_index (int): The index of the die assigned to defense.

        Raises:
            ArgumentError: If an index is outside the range 0 to 2 or if
                multiple stats use the same die.
        """
        if move_dice_index < 0 or move_dice_index > 2:
            raise ArgumentError("Index for move should be betwin 0 and 2")
        
        if attack_dice_index < 0 or attack_dice_index > 2:
            raise ArgumentError("Index for attack should be betwin 0 and 2")
        
        if defense_dice_index < 0 or defense_dice_index > 2:
            raise ArgumentError("Index for defense should be betwin 0 and 2")
        

        if len({move_dice_index,attack_dice_index,defense_dice_index}) != 3:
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

        player.move_total = player.move + player.dices[self.move_dice_index]
        player.attack_total = player.attack + player.dices[self.attack_dice_index]
        player.defense_total = player.defense + player.dices[self.defense_dice_index]