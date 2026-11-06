from collections.abc import Callable

from actions.errors.MoveNotValid import MoveNotValid
from actions.errors.PlayerNotExiste import PlayerNotExiste
from interfaces.IAction import IAction
from interfaces.IActionError import IActionError
from managers.VerifManager import VerifManager
from models.board.Map import Map


class MoveAction(IAction):
    """
    Move the player to a new tile.

    Attributes:
        player (int): The index of the player to move.
        new_x (int): The x axis of the new tile.
        new_y (int): The y axis of the new tile.
        player_not_existe (Callable[[IActionError], None] | None): Called when
            the player index is invalid.
        move_not_valid (Callable[[IActionError], None] | None): Called when
            the requested movement is invalid.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.
    """
    def __init__(
        self,
        player: int,
        new_x: int,
        new_y: int,
        player_not_existe: Callable[[IActionError], None] | None = None,
        move_not_valid: Callable[[IActionError], None] | None = None,
    ):
        """
        Create an action that validates the request, then moves the player.

        Args:
            player (int): The index of the player to move.
            new_x (int): The x axis of the new tile.
            new_y (int): The y axis of the new tile.
            player_not_existe: Callback for an invalid player index.
            move_not_valid: Callback for an invalid movement.
        """
        self.player = player
        self.new_x = new_x
        self.new_y = new_y
        self.player_not_existe = player_not_existe
        self.move_not_valid = move_not_valid

    def execute(self, map: Map) -> None:
        """
        Apply the movement to the map or report the first validation error.

        Args:
            map (Map): The map on which to apply the modifications.
        """

        if self.player < 0 or self.player >= len(map.players):
            if self.player_not_existe is not None:
                self.player_not_existe(PlayerNotExiste(self.player))
            return

        player = map.players[self.player]

        if not VerifManager.is_valid_movement(player, self.new_x, self.new_y, map):
            if self.move_not_valid is not None:
                self.move_not_valid(MoveNotValid(self.player, self.new_x, self.new_y))
            return

        player.posx = self.new_x
        player.posy = self.new_y