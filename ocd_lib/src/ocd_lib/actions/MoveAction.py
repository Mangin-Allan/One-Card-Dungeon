from ocd_lib.actions.errors.MoveNotValid import MoveNotValid
from ocd_lib.actions.errors.PlayerNotExiste import PlayerNotExiste
from ocd_lib.actions.interfaces.IPlayerAction import IPlayerAction
from ocd_lib.actions.interfaces.IReversibleAction import IReversibleAction
from ocd_lib.managers.VerifManager import VerifManager
from ocd_lib.models.board.Map import Map


class MoveAction(IPlayerAction, IReversibleAction):
    """
    Move the player to a new tile.
    This action can be reversed.

    Attributes:
        player (int): The index of the player to move.
        new_x (int): The x axis of the new tile.
        new_y (int): The y axis of the new tile.
        old_x (int): The old x axis before the move (for the reverse).
        old_x (int): The old y axis before the move (for the reverse).
        cost (int): The cost of the move (for the reverse).

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.
        reverse(self, map: Map) -> None:
            Reverse the action.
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

        Raises:
            PlayerNotExiste: If the selected player isn't in the list of players.
            MoveNotValid: If the selected move in not applicable.
        """

        if self.player < 0 or self.player >= len(map.players):
            raise PlayerNotExiste(self.player)

        player = map.players[self.player]

        cost = VerifManager.reachable_tiles(player, map).get((self.new_x, self.new_y))
        if cost is None:
            raise MoveNotValid(self.player, self.new_x, self.new_y)

        #reverse info
        self.old_x = player.posx
        self.old_y = player.posy
        self.cost = cost

        # apply modification
        player.posx = self.new_x
        player.posy = self.new_y
        player.move_total -= cost

        

    def reverse(self, map: Map) -> None:
        """
        Reverse the action.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        player = map.players[self.player]
        player.posx = self.old_x
        player.posy = self.old_y
        player.move_total += self.cost