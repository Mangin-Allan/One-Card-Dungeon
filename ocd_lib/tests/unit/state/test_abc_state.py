from ctypes import ArgumentError

import pytest
from ocd_lib.actions.interfaces.IReversibleAction import IReversibleAction
from ocd_lib.models.board.Map import Map
from ocd_lib.state.StatePlayer import StatePlayer
from utils.create_map import sample_board


def _board():
    board = sample_board()
    board.createMap(0)
    return board


class ReverseProbe(IReversibleAction):
    def __init__(self, player: int, name: str, reversed_actions: list[str]) -> None:
        super().__init__(player)
        self.name = name
        self.reversed_actions = reversed_actions

    def reverse(self, map: Map) -> None:
        self.reversed_actions.append(self.name)


def test_can_reverse_checks_recent_actions_and_their_player() -> None:
    board = _board()
    state = StatePlayer(board)
    state.past_actions = [
        ReverseProbe(0, "older", []),
        ReverseProbe(1, "latest", []),
    ]

    assert state.can_reverse(1, 1)
    assert not state.can_reverse(0, 1)
    assert not state.can_reverse(1, 2)
    assert not state.can_reverse(1)
    assert not state.can_reverse(1, 3)


def test_can_reverse_rejects_non_reversible_actions_and_invalid_counts() -> None:
    board = _board()
    state = StatePlayer(board)
    state.past_actions = [ReverseProbe(0, "reversible", []), object()]

    assert not state.can_reverse(0)
    state.past_actions.clear()
    assert not state.can_reverse(0)

    with pytest.raises(ArgumentError, match="negative amount"):
        state.can_reverse(0, -2)


def test_reverse_undoes_recent_actions_in_reverse_order_and_removes_them() -> None:
    board = _board()
    state = StatePlayer(board)
    reversed_actions: list[str] = []
    older = ReverseProbe(0, "older", reversed_actions)
    latest = ReverseProbe(0, "latest", reversed_actions)
    state.past_actions = [older, latest]

    state.reverse(board, 1)
    assert reversed_actions == ["latest"]
    assert state.past_actions == [older]

    state.reverse(board)
    assert reversed_actions == ["latest", "older"]
    assert state.past_actions == []


def test_reverse_rejects_invalid_counts() -> None:
    board = _board()
    state = StatePlayer(board)
    state.past_actions = [ReverseProbe(0, "only", [])]

    with pytest.raises(ArgumentError, match="negative amount"):
        state.reverse(board, -2)
    with pytest.raises(ArgumentError, match="more action"):
        state.reverse(board, 2)
