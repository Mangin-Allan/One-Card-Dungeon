from ocd_lib.actions.errors.StatAtMax import StatAtMax
from ocd_lib.actions.interfaces.IEndLvlAction import IEndLVLAction
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


class RewardStatAction(IEndLVLAction):
    """
    Reward the player by adding the selected amount to their stats.

    A base stat can't go above MAX_BASE_STAT: the reward is refused (StatAtMax), the player
    chooses another one.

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

    MAX_BASE_STAT = 6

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

        super().__init__(player)

        self.range = range
        self.attack = attack
        self.defense = defense
        self.move = move
    


    def execute(self, map: Map) -> None:
        """
        Apply the modification to the map.

        Args:
            map (Map): The map on which to apply the modifications.

        Raises:
            StatAtMax: If a stat would go above MAX_BASE_STAT (nothing is changed then).
        """

        player: AbcPlayer = map.players[self.player]

        for stat, amount, value in (
            ("range", self.range, player.range),
            ("attack", self.attack, player.attack),
            ("defense", self.defense, player.defense),
            ("move", self.move, player.move),
        ):
            if amount > 0 and value + amount > self.MAX_BASE_STAT:
                raise StatAtMax(self.player, stat, self.MAX_BASE_STAT)

        player.range += self.range
        player.attack += self.attack
        player.defense += self.defense
        player.move += self.move