from collections.abc import Callable

from interfaces.IAction import IAction
from managers.VerifManager import VerifManager
from models.board.Map import Map


class MoveAction(IAction):
    """
    Move the player to a new tile.

    Attributes:
        player (int): The index of the player to move.
        new_x (int): The x axis of the new tile.
        new_y (int): The y axix of the new tile.
        failed (Callable[[str],None]): A function called when the execution failed.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """
    def __init__(self, player: int, new_x: int, new_y: int, failed: Callable[[str],None]):
        """
        Create an action that will verify is the request is valid, then move the player.

        Args:
            player (int): The index of the player to move.
            new_x (int): The x axis of the new tile.
            new_y (int): The y axix of the new tile.
            failed (Callable[[str],None]): A function called when the execution failed.
        """
        self.player = player
        self.new_x = new_x
        self.new_y = new_y
        self.failed = failed
    
    def execute(self, map: Map) -> None:
        """
        Apply the modification to the map.

        Args:
            map (Map): The map on which to apply the modifications.
        """

        if self.player < 0 or self.player > len(map.players):
            self.failed("Player not in list")
            return
        
        player = map.players[self.player]

        
        if not VerifManager.is_valid_movement(player,self.new_x,self.new_y,map):
            self.failed("Move not valid")
            return
        
        player.posx = self.new_x
        player.posy = self.new_y