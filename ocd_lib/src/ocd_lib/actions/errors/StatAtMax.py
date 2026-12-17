from ocd_lib.interfaces.IActionError import IActionError


class StatAtMax(IActionError):
    """
    A level-end reward would put a base stat of the player above its maximum.

    Attributes:
        player (int): The index of the player.
        stat (str): The stat that can't go higher (move, attack, defense or range).
        maximum (int): The maximum of a base stat.
    """

    def __init__(self, player: int, stat: str, maximum: int) -> None:
        super().__init__()
        self.player = player
        self.stat = stat
        self.maximum = maximum

    def get_info(self) -> str:
        return f"Player {self.player} already has the maximum {self.stat} ({self.maximum})"
