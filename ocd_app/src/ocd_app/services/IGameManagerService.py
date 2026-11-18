"""What the views need from a game, so they can be tested without the real game manager."""

from abc import ABC, abstractmethod
from pathlib import Path

from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Board import Board
from ocd_lib.state.AbcState import AbcState


class IGameManagerService(ABC):
    """
    The game seen by the application: its board, its state, the actions and the save.

    The real implementation is LibGameManagerService; the tests use FakeGameManagerService.

    Methods:
        next(self) -> None:
            Advance the game state to the next turn.
        execute(self, action: IAction) -> None:
            Execute an action in the current game state.
        board(self) -> Board:
            Return the current game board.
        state(self) -> AbcState:
            Return the current state of the game.
        save(self, path: Path) -> None:
            Save the current game to a file.
        game_id(self) -> str:
            Return the identifier of the game.
    """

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
    @abstractmethod
    def save(self, path: Path) -> None:
        """
        Save the current game to a file.

        Args:
            path (Path): The file to write.
        """

    @abstractmethod
    def game_id(self) -> str:
        """Return the identifier of the game, which names its save file."""
