from collections.abc import Callable
from pathlib import Path
from unittest.mock import MagicMock

from ocd_app.services.IGameManagerService import IGameManagerService
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Map import Map
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateRollDice import StateRollDice


class FakeGameManagerService(IGameManagerService):
    """
    A game manager for the tests of the views and view models.
    It respects IGameManagerService, but without the real state machine:
    the test chooses the current state, and the actions are applied directly on the map.

    Attributes:
        map (Map): The map of the game, typed without None to be used directly in the tests.
        executed (list[IAction]): Every action given to execute, in order.
        next_calls (int): How many times next was called.
        saved_paths (list[Path]): Every path given to save, in order. Nothing is written.
        on_next (Callable[[], None] | None): Called by next, to simulate a state change.
    """

    def __init__(self, current_map: Map, state_type: type[AbcState] = StateRollDice, game_id: str = "game_test"):
        self.map = current_map
        self._board = MagicMock(spec=Board)
        self._board.current_map = current_map
        self._board.current_map_index = 0
        self._state: AbcState = state_type(self._board)
        self.executed: list[IAction] = []
        self.next_calls = 0
        self.saved_paths: list[Path] = []
        self._game_id = game_id
        self.on_next: Callable[[], None] | None = None

    def remove_current_map(self) -> None:
        """Simulate a board without a current map."""
        self._board.current_map = None

    def set_state(self, state_type: type[AbcState]) -> None:
        """Put the game in a new state."""
        self._state = state_type(self._board)

    def next(self) -> None:
        self.next_calls += 1
        if self.on_next is not None:
            self.on_next()

    def execute(self, action: IAction):
        self.executed.append(action)
        action.execute(self._board.current_map)

    def board(self) -> Board:
        return self._board

    def state(self) -> AbcState:
        return self._state

    def save(self, path: Path) -> None:
        self.saved_paths.append(path)

    def game_id(self) -> str:
        return self._game_id
