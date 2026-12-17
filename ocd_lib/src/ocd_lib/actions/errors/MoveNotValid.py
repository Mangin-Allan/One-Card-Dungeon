from ocd_lib.interfaces.IActionError import IActionError


class MoveNotValid(IActionError):

    def __init__(self, player: int, posx: int, posy: int) -> None:
        super().__init__()
        self.player = player
        self.posx = posx
        self.posy = posy

    def get_info(self) -> str:
        return f"Move of player {self.player} to ({self.posx},{self.posy}) not valid"
