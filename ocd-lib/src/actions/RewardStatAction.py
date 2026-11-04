from interfaces.IAction import IAction
from models.board.Map import Map
from models.entities.AbcPlayer import AbcPlayer


class RewardStatAction(IAction):
    """
    Reward the player by adding the selected amount to his stats.

    Attributes:
        player (int): The index of the player on which to modify the stats.
        range (int, optional): The amount to add to his range. Default : 0
        attack (int, optional): The amount to add to his attack. Default : 0
        defense (int, optional): The amount to add to his defense. Default : 0
        move (int, optional): The amount to add to his move. Default : 0

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """
    
    def __init__(self, player: int, range: int = 0, attack: int = 0, defense: int = 0, move: int = 0):
        """
        Create an action that add the selected amout to the stats of the selected player.

        Args:
            player (int): The index of the player on which to modify the stats.
            range (int, optional): The amount to add to his range. Default : 0
            attack (int, optional): The amount to add to his attack. Default : 0
            defense (int, optional): The amount to add to his defense. Default : 0
            move (int, optional): The amount to add to his move. Default : 0
        """

        super().__init__()

        self.player = player
        self.range = range
        self.attack = attack
        self.defense = defense
        self.move = move
    


    def execute(self, map: Map):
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