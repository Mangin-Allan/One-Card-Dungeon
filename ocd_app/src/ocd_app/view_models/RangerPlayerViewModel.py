"""The view model of a ranger, independent from pygame."""

from ocd_app.view_models.DiceAssignmentRangerViewModel import (
    DiceAssignmentRangerViewModel,
)
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.PlayerViewModel import PlayerViewModel


class RangerPlayerViewModel(PlayerViewModel):
    """
    A ranger: while the skill is available (once per level), a die can go to the range instead of the move.

    Attributes:
        game_manager (IGameManagerService): The game, which executes the actions.
        player_index (int): The index of the player on the map.

    Methods:
        new_dice_assignment(self) -> DiceAssignmentViewModel:
            The assignment with the range slot while the skill is available.
    """

    def new_dice_assignment(self) -> DiceAssignmentViewModel:
        """
        Start the assignment of the rolled dice, with the range slot while the skill is available.

        Returns:
            DiceAssignmentViewModel: A DiceAssignmentRangerViewModel while the skill is available.
        """
        if self.player.skill_available:
            return DiceAssignmentRangerViewModel(self.player.dices)
        return super().new_dice_assignment()
