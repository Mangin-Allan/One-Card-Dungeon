from abc import ABC, abstractmethod

from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Board import Board
from ocd_lib.state.AbcState import AbcState


class IGameManagerService(ABC):
       

    @abstractmethod
    def next(self) -> None:
        """Advance the game state to the next turn."""

    @abstractmethod
    def execute(self, action: IAction):
        """
        Execute an action in the current game state.

        Args:
            action (IAction): The action to be executed.
        """
    @abstractmethod
    def board(self) -> Board:
        """Return the current game board."""

    @abstractmethod
    def state(self) -> AbcState:
        """Return the current state of the game."""