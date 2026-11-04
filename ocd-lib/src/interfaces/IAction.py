from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from models.board.Map import Map


class IAction(ABC):
    """
    An action by the player that will affect the board.
    It's implementation should be a single action.
    The parameters should be given in it's constructor.
    The execution part is located in the execute fonction.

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
        It's implementation should be a single action, with it's parameters given in the class's constructor.

        Args:
            map (Map): The board on which to apply the modifications.
        """
        
