from ocd_lib.interfaces.IRewardAction import IRewardAction
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


class RewardStatAction(IRewardAction):
    """
    Reward the player by adding the selected amount to their stats.

    Attributes:
        player (int): The index of the player on which to modify the stats.
        range (int, optional): The amount to add to their range. Default: 0
        attack (int, optional): The amount to add to their attack. Default: 0
        defense (int, optional): The amount to add to their defense. Default: 0
        move (int, optional): The amount to add to their move. Default: 0

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """
    
    def __init__(self, player: int, range: int = 0, attack: int = 0, defense: int = 0, move: int = 0) -> None:
        """
        Create an action that add the selected amount to the stats of the selected player.

        Args:
            player (int): The index of the player on which to modify the stats.
            range (int, optional): The amount to add to their range. Default: 0
            attack (int, optional): The amount to add to their attack. Default: 0
            defense (int, optional): The amount to add to their defense. Default: 0
            move (int, optional): The amount to add to their move. Default: 0
        """

        super().__init__()

        self.player = player
        self.range = range
        self.attack = attack
        self.defense = defense
        self.move = move
    


    def execute(self, map: Map) -> None:
        """
        Apply the modification to the map.

        Args:
            map (Map): The map on which to apply the modifications.
        """

        player: AbcPlayer = map.players[self.player]

        player.range += self.range
        player.attack += self.attack
        player.defense += self.defense
        player.move += self.move