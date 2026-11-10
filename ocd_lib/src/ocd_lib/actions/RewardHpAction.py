from ocd_lib.interfaces.IRewardAction import IRewardAction
from ocd_lib.models.board.Map import Map


class RewardHpAction(IRewardAction):
    """
    Reward the player by filling up their hp.

    Attributes:
        player (int): The index of the player on which to fill up the hp.

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """
    def __init__(self,player: int) -> None:
        """
        Create an action that will fill up the hp of the selected player.

        Args:
            player (int): The index of the player on which to fill up the hp.
        """
        super().__init__()

        self.player = player
    
    def execute(self, map: Map) -> None:
        """
        Apply the modification to the map.

        Args:
            map (Map): The map on which to apply the modifications.
        """
        map.players[self.player].hp = map.players[self.player].max_hp