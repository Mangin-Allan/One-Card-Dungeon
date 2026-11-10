from ocd_lib.interfaces.IActionError import IActionError


class NotEnoughAttack(IActionError):
    def __init__(self, player: int, req_attack: int) -> None:
        super().__init__()
        self.player = player
        self.req_attack = req_attack

    def get_info(self) -> str:
        return f"Player {self.player} have less than {self.req_attack} requierd"
