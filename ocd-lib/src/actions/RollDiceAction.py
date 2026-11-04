from random import randint

from interfaces.IAction import IAction
from models.board.Map import Map


class RollDiceAction(IAction):
    """
    Roll the dice to a random value for a player.

    Attributes:
        player (int): The index of the player to modify attibut.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """
    def __init__(self,player: int):
        """
        Create an action that roll player's dice.

        Args:
            player (int): The index of the player to modify attibut.
        """
        self.player = player

    def execute(self,map: Map):
        """
        Apply the modification to the map.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        player = map.players[self.player]

        player.move_total = player.move + randint(1,6)
        player.attack_total = player.attack + randint(1,6)
        player.defense_total = player.defense + randint(1,6)