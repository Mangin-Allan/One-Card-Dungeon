"""The view model of a player whose skill rolls the dice again, independent from pygame."""

from ocd_app.view_models.PlayerViewModel import PlayerViewModel
from ocd_lib.interfaces.IActionError import IActionError


class RerollPlayerViewModel(PlayerViewModel):
    """
    A player whose skill rolls the three dice again before they are assigned (the witch, once per level).

    Attributes:
        game_manager (IGameManagerService): The game, which executes the actions.
        player_index (int): The index of the player on the map.

    Methods:
        has_reroll_skill (property) -> bool:
            True: the skill rolls the dice again.
        can_reroll (property) -> bool:
            Whether the skill is still available and its condition is met.
        reroll(self) -> bool:
            Roll the dice again with the skill.
    """

    @property
    def has_reroll_skill(self) -> bool:
        """The skill of the player rolls the dice again."""
        return True

    @property
    def can_reroll(self) -> bool:
        """Whether the skill is still available and its condition is met."""
        return self.player.skill_available and self._condition_met()

    def _condition_met(self) -> bool:
        """
        The condition of the skill, besides being available: none here.

        Returns:
            bool: True if the skill can be used.
        """
        return True

    def reroll(self) -> bool:
        """
        Roll the dice again with the skill.

        Returns:
            bool: True if the dice were rolled again.
        """
        skill = self.player.skill(self.player_index)
        if not self.can_reroll or skill is None:
            return False
        try:
            self.game_manager.execute(skill)
        except IActionError:
            return False
        return True
