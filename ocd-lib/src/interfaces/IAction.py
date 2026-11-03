from abc import ABC, abstractmethod

from models.board.Board import Board


class IAction(ABC):
    """
    Reward the player by filling up his pv

    Attributes:
        None

    Methods:
        execute(self, board: Board) -> None:
            Apply the modification to the board.    
    """

    @abstractmethod
    def execute(self, board: Board) -> None:
        """
        Apply the modification to the board.
        It's implementation should be a single action, with it's parameters given in the class's constructor.

        Args:
            board (Board): The board on which to apply the modifications.
        """
        pass
