from ocd_lib.interfaces.IActionError import IActionError


class MonsterNotExiste(IActionError):
    """
    When the selected monster dosn't existe.

    Methods:
        get_info(self) -> str:
            Get More information about the error.
    """

    def __init__(self, monster_index: int) -> None:
        super().__init__()
        self.monster_index = monster_index

    def get_info(self) -> str:
        return f"Monster {self.monster_index} not in list"