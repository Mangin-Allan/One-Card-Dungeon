"""The view model of a barbarian, independent from pygame."""

from ocd_app.view_models.RerollPlayerViewModel import RerollPlayerViewModel


class BarbarianPlayerViewModel(RerollPlayerViewModel):
    """
    A barbarian: his skill rolls the dice again, once per turn, only at exactly 1 HP.

    Attributes:
        game_manager (IGameManagerService): The game, which executes the actions.
        player_index (int): The index of the player on the map.
    """

    def _condition_met(self) -> bool:
        """
        The barbarian needs exactly 1 HP.

        Returns:
            bool: True if the barbarian has exactly 1 HP.
        """
        return self.player.hp == 1
