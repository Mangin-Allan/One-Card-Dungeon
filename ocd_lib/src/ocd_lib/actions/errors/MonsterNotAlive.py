from ocd_lib.interfaces.IActionError import IActionError


class MonsterNotAlive(IActionError):
    """
    When the monster is not alive anymore.

    Methods:
        get_info(self) -> str:
            Get More information about the error.
    """

    def __init__(self, monster_index: int) -> None:
        super().__init__()
        self.monster_index = monster_index

    def get_info(self) -> str:
        return f"Monster {self.monster_index} not alive anymore"