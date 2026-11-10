from ocd_lib.interfaces.IActionError import IActionError


class NotInRange(IActionError):
    def __init__(self, monster: int) -> None:
        super().__init__()
        self.monster = monster
    
    def get_info(self) -> str:
        return f"Monster {self.monster} not in range"