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

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """
    def __init__(self, player: int, new_x: int, new_y: int):
        """
        Create an action that will verify is the request is valid, then move the player.

        Args:
            player (int): The index of the player to move.
            new_x (int): The x axis of the new tile.
            new_y (int): The y axix of the new tile.
        """
        self.player = player
        self.new_x = new_x
        self.new_y = new_y
    
    def execute(self, map: Map) -> None:
        """
        Apply the modification to the map.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        player = map.players[self.player]

        # TODO: à changer, la méthode de vérif ne prends pas compte de move_total
        if not VerifManager.is_valid_movement(player,self.new_x,self.new_y,map):
            return
        
        player.posx = self.new_x
        player.posy = self.new_y