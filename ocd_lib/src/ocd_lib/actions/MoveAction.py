from ocd_lib.actions.errors.MoveNotValid import MoveNotValid
from ocd_lib.actions.errors.PlayerNotExiste import PlayerNotExiste
from ocd_lib.actions.interfaces.IPlayerAction import IPlayerAction
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Map import Map


class MoveAction(IPlayerAction):
    """
    Move the player to a new tile.

    Attributes:
        player (int): The index of the player to move.
        new_x (int): The x axis of the new tile.
        new_y (int): The y axis of the new tile.
    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.
    """
    def __init__(
        self,
        player: int,
        new_x: int,
        new_y: int,
    ):
        """
        Create an action that validates the request, then moves the player.

        Args:
            player (int): The index of the player to move.
            new_x (int): The x axis of the new tile.
            new_y (int): The y axis of the new tile.
        """
        self.player = player
        self.new_x = new_x
        self.new_y = new_y

    def execute(self, map: Map) -> None:
        """
        Apply the movement to the map or raise the first validation error.

        Args:
            map (Map): The map on which to apply the modifications.
        """

        if self.player < 0 or self.player >= len(map.players):
            raise PlayerNotExiste(self.player)

        player = map.players[self.player]

        if not VerifManager.is_valid_movement(player, self.new_x, self.new_y, map):
            raise MoveNotValid(self.player, self.new_x, self.new_y)

        delta_x = abs(self.new_x - player.posx)
        delta_y = abs(self.new_y - player.posy)
        cost = min(delta_x, delta_y) * 3 + abs(delta_x - delta_y) * 2

        player.posx = self.new_x
        player.posy = self.new_y
        player.move_total -= cost