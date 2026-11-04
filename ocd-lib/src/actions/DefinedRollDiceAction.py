from interfaces.IAction import IAction
from models.board.Map import Map


class DefinedRollDiceAction(IAction):
    """
    Roll the dice to a defined value for a player.

    Attributes:
        player (int): The index of the player to modify attibut.
        move_list (list[int]): The list of value that will be assigned to the move dice.
        attack_list (list[int]): The list of value that will be assigned to the attack dice.
        defense_list (list[int]): The list of value that will be assigned to the defense dice.
        current_index (int): The next index that will be taken to the list.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """

    def __init__(self,player: int, move_list: list[int], attack_list: list[int], defense_list: list[int]):
        """
        Create an action that define player's dice.
        It will automatically start over when the current index is at the end of the list

        Args:
            player (int): The index of the player to modify attibut.
                move_list (list[int]): The list of value that will be assigned to the move dice.
                attack_list (list[int]): The list of value that will be assigned to the attack dice.
                defense_list (list[int]): The list of value that will be assigned to the defense dice.
        """
        self.player = player
        self.move_list = move_list
        self.attack_list = attack_list
        self.defense_list = defense_list
        self.current_index = 0

    def execute(self,map: Map):
        """
        Apply the modification to the map.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        player = map.players[self.player]

        player.move_total = player.move + self.move_list[self.current_index]
        player.attack_total = player.attack + self.attack_list[self.current_index]
        player.defense_total = player.defense + self.defense_list[self.current_index]

        self.current_index = (self.current_index + 1) % len(self.move_list)