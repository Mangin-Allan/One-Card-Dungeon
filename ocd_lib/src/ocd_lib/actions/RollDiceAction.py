from random import randint

from ocd_lib.actions.Interfaces.IRollDiceAction import IRollDiceAction
from ocd_lib.models.board.Map import Map


class RollDiceAction(IRollDiceAction):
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
        super().__init__(player)

    def execute(self,map: Map):
        """
        Apply the modification to the map.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        player = map.players[self.player]

        player.dices = (randint(1,6),randint(1,6),randint(1,6))
