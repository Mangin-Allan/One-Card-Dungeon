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
        The player pays the cost of the cheapest path to the tile, around the walls and the entities.

        Args:
            map (Map): The map on which to apply the modifications.
        """

        if self.player < 0 or self.player >= len(map.players):
            raise PlayerNotExiste(self.player)

        player = map.players[self.player]

        cost = VerifManager.reachable_tiles(player, map).get((self.new_x, self.new_y))
        if cost is None:
            raise MoveNotValid(self.player, self.new_x, self.new_y)

        player.posx = self.new_x
        player.posy = self.new_y
        player.move_total -= cost