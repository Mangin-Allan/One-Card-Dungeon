from ocd_lib.interfaces.IActionError import IActionError


class SkillNotAvailable(IActionError):

    def __init__(self, player: int) -> None:
        super().__init__()
        self.player = player

    def get_info(self) -> str:
        return f"The skill of player {self.player} is not available"
