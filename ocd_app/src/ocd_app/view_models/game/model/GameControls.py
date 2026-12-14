"""What the player can do now on the game screen."""

from dataclasses import dataclass

from ocd_app.view_models.game.model.WaitingButtonStatus import WaitingButtonStatus


@dataclass(frozen=True)
class GameControls:
    """
    What the player can do now: the buttons shown, and whether the dice are shown.

    Attributes:
        dice_shown (bool): Whether the tray of the dice is shown (rolling and assigning the dice).
        skill_shown (bool): Whether the skill button is shown (while the player assigns their dice).
        assigning (bool): Whether the player places their dice now.
        can_roll_dice (bool): Whether the Roll Dice button is shown.
        can_end_turn (bool): Whether the End Turn button is shown.
        can_rollback (bool): Whether the button that cancels the last action is shown.
        can_use_skill (bool): Whether the skill can roll the dice again now.
        can_save (bool): Whether the gear opens the pause menu now.
        waiting (WaitingButtonStatus | None): What the player waits for, None when they play.
    """

    dice_shown: bool
    skill_shown: bool
    assigning: bool
    can_roll_dice: bool
    can_end_turn: bool
    can_rollback: bool
    can_use_skill: bool
    can_save: bool
    waiting: WaitingButtonStatus | None
