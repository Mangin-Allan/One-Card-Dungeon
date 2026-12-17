from ocd_lib.interfaces.IActionError import IActionError


class PlayerNotExiste(IActionError):

    def __init__(self, player: int) -> None:
        super().__init__()
        self.player = player

    def get_info(self) -> str:
        return f"Player {self.player} not in list"
    