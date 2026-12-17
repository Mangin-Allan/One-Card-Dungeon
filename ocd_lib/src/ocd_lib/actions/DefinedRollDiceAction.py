from ocd_lib.actions.interfaces.IRollDiceAction import IRollDiceAction
from ocd_lib.models.board.Map import Map


class DefinedRollDiceAction(IRollDiceAction):
    """
    Roll the dice to a defined value for a player.

    Attributes:
        player (int): The index of the player to modify attibut.
        dice_list (list[tuple[int,int,int]]): The list of value that will be assigned to the move dice.
        current_index (int): The next index that will be taken to the list.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """

    def __init__(self,player: int, dice_list: list[tuple[int,int,int]]):
        """
        Create an action that define player's dice.
        It will automatically start over when the current index is at the end of the list

        Args:
            player (int): The index of the player to modify attibut.
            dice_list (list[tuple[int,int,int]]): The list of value that will be assigned to the move dice.
        """
        super().__init__(player)
        self.dice_list = dice_list
        self.current_index = 0

    def execute(self,map: Map):
        """
        Apply the modification to the map.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        player = map.players[self.player]

        player.dices = self.dice_list[self.current_index]

        self.current_index = (self.current_index + 1) % len(self.dice_list)