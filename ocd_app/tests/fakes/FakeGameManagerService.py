import json
from collections.abc import Callable
from unittest.mock import MagicMock

from ocd_app.shared.IGameManagerService import IGameManagerService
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
        serialise_calls (int): How many times serialise was called.
        on_next (Callable[[], None] | None): Called by next, to simulate a state change.
        index (int): The index of the local player (1 for player 2 in multiplayer).
        ended (bool): Whether the other player has left the game.
        left (bool): Whether leave was called.
        turn (int): Written in the JSON of the game, to tell two turns apart.
        multiplayer (bool): Whether the game is played with another player over the network.
        rewarded (list[int]): The players who have chosen their reward of the end of level.
        reconnecting (bool): Whether the connection to the game server is cut and coming back.
        pseudos (list[str]): The pseudos of the players sent by the game server (multiplayer).
        on_state_updated (Callable[[], None] | None): What the screen asked to be called when the
            game server sends a state (the test calls it, as the thread of the connection does).
    """

    def __init__(self, current_map: Map, state_type: type[AbcState] = StateRollDice, game_id: str = "game_test"):
        self.map = current_map
        self._board = MagicMock(spec=Board)
        self._board.current_map = current_map
        self._board.current_map_index = 0
        self._board.turn_number = 1
        self._state: AbcState = state_type(self._board)
        self.executed: list[IAction] = []
        self.next_calls = 0
        self.reverse_calls = 0
        self.can_reverse_calls: list[tuple[int, int]] = []
        self.can_reverse_result = False
        self.serialise_calls = 0
        self._game_id = game_id
        self.on_next: Callable[[], None] | None = None
        self.on_reverse: Callable[[], None] | None = None
        self.index = 0
        self.ended = False
        self.left = False
        self.turn = 0
        self.multiplayer = False
        self.rewarded: list[int] = []
        self.reconnecting = False
        self.pseudos: list[str] = []
        self.on_state_updated: Callable[[], None] | None = None

    def remove_current_map(self) -> None:
        """Simulate a board without a current map."""
        self._board.current_map = None

    def set_state(self, state_type: type[AbcState]) -> None:
        """Put the game in a new state."""
        self._state = state_type(self._board)

    def next(self) -> None:
        self.next_calls += 1
        previous_state = self._state
        if self.on_next is not None:
            self.on_next()
        if isinstance(self._state, StateRollDice) and not isinstance(previous_state, StateRollDice):
            self._board.turn_number += 1

    def execute(self, action: IAction):
        self.executed.append(action)
        action.execute(self._board.current_map)

    def reverse(self, number: int = -1):
        self.reverse_calls += 1
        if self.on_reverse is not None:
            self.on_reverse()

    def can_reverse(self, player: int, number: int = -1) -> bool:
        self.can_reverse_calls.append((player, number))
        return self.can_reverse_result

    def board(self) -> Board:
        return self._board

    def state(self) -> AbcState:
        return self._state

    def serialise(self) -> str:
        self.serialise_calls += 1
        return json.dumps({"game": self._game_id, "turn": self.turn})

    def game_id(self) -> str:
        return self._game_id

    @property
    def player_index(self) -> int:
        return self.index

    @property
    def is_multiplayer(self) -> bool:
        return self.multiplayer

    @property
    def rewarded_players(self) -> list[int]:
        return self.rewarded

    @property
    def player_pseudos(self) -> list[str]:
        return self.pseudos

    def set_on_state_updated(self, callback: Callable[[], None] | None) -> None:
        self.on_state_updated = callback

    @property
    def is_reconnecting(self) -> bool:
        return self.reconnecting

    @property
    def has_ended(self) -> bool:
        return self.ended

    def leave(self) -> None:
        self.left = True
