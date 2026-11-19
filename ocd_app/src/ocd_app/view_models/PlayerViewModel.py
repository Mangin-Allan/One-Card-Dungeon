"""What the game screen does with the player, depending on their character, independent from pygame."""

from ocd_app.services.IGameManagerService import IGameManagerService
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


class PlayerViewModel:
    """
    The player of the game screen, for a character without a skill used on the screen
    (the base player, the paladin). The other characters get a subclass (see PlayerViewModelFactory).

    Attributes:
        game_manager (IGameManagerService): The game, which executes the actions.
        player_index (int): The index of the player on the map.

    Methods:
        player (property) -> AbcPlayer:
            The player on the current map.
        has_reroll_skill (property) -> bool:
            Whether the skill of the player rolls the dice again.
        can_reroll (property) -> bool:
            Whether the dice can be rolled again now with the skill.
        reroll(self) -> bool:
            Roll the dice again with the skill.
        new_dice_assignment(self) -> DiceAssignmentViewModel:
            Start the assignment of the rolled dice.
    """

    def __init__(self, game_manager: IGameManagerService, player_index: int) -> None:
        """
        Create the view model of a player.

        Args:
            game_manager (IGameManagerService): The game, which executes the actions.
            player_index (int): The index of the player on the map.
        """
        self.game_manager = game_manager
        self.player_index = player_index

    @property
    def player(self) -> AbcPlayer:
        """The player on the current map.

        Raises:
            ValueError: If the game has no current map.
        """
        current_map = self.game_manager.board().current_map
        if current_map is None:
            raise ValueError("The game has no current map.")
        return current_map.players[self.player_index]

    @property
    def has_reroll_skill(self) -> bool:
        """Whether the skill of the player rolls the dice again: no skill here."""
        return False

    @property
    def can_reroll(self) -> bool:
        """Whether the dice can be rolled again now with the skill: never here."""
        return False

    def reroll(self) -> bool:
        """
        Roll the dice again with the skill: nothing here.

        Returns:
            bool: True if the dice were rolled again.
        """
        return False

    def new_dice_assignment(self) -> DiceAssignmentViewModel:
        """
        Start the assignment of the rolled dice to the move, the attack and the defense.

        Returns:
            DiceAssignmentViewModel: No die is assigned yet.
        """
        return DiceAssignmentViewModel(self.player.dices)
