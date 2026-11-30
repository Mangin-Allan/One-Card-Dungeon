from abc import ABC, abstractmethod

from ocd_lib.models.board.Map import Map


class IReversibleAction(ABC):
    """
    State if an action is reversible. If so, implement it in rollback.
    """

    def __init__(self, player: int) -> None:
        super().__init__()
        self.player = player

    @abstractmethod
    def reverse(self, map: Map) -> None:
        """
        Reverse the action that have been executed if possible.

        Args:
            map (Map): The map on which to apply the modifications.
        """