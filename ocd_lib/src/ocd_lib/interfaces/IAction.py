from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ocd_lib.models.board.Map import Map


class IAction(ABC):
    """
    An action by the player that will affect the board.
    Its implementation should be a single action.
    The parameters should be given in its constructor.
    The execution part is located in the execute function.

    Attributes:
        None

    Methods:
        execute(self, map: Map) -> None:
            Apply the modification to the map.    
    """

    @abstractmethod
    def execute(self, map: Map) -> None:
        """
        Apply the modification to the map.
        Its implementation should be a single action, with its parameters given in the class's constructor.

        Args:
            map (Map): The board on which to apply the modifications.
        """
        
