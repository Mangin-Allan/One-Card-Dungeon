from importlib.resources import files
from unittest.mock import MagicMock

import ocd_app.services.RemoteGameManagerService as remote_module
import pytest
from ocd_app.services.RemoteGameManagerService import RemoteGameManagerService
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice


@pytest.fixture
def bridge(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    bridge = MagicMock()
    monkeypatch.setattr(remote_module, "WebSocketBridge", MagicMock(return_value=bridge))
    return bridge


def _board() -> Board:
    path = str(files("ocd_lib.loaders.difficultyLevel.twoPlayer").joinpath("DifficultyMapEasy.json"))
    players = [PlayerFactory.create_default("Witch"), PlayerFactory.create_default("Ranger")]
    return GameManager.new_game(path, players).board


def _receive(service: RemoteGameManagerService, message: dict[str, object]) -> None:
    service._on_server_message(message)
    service.consume_dirty()


def test_full_state_interprets_the_current_state_and_action_history(bridge: MagicMock) -> None:
    board = _board()
    service = RemoteGameManagerService("r1", 0, board)
    _receive(
        service,
        {
            "type": "FULL_STATE",
            "state": {
                "current_state": "StatePlayer",
                "level": 0,
                "round": 0,
                "turn_number": 6,
                "past_actions": {
                    "0": {"reversible": False},
                    "1": {"reversible": True, "player": 0},
                },
                "monsters": {str(index): {} for index, _ in enumerate(board.current_map.monsters)},
            },
        },
    )

    assert isinstance(service.state(), StatePlayer)
    assert board.turn_number == 6
    assert service.can_reverse(0, 1)
    assert not service.can_reverse(1, 1)
    assert not service.can_reverse(0)


def test_turn_counter_comes_from_the_server_state(bridge: MagicMock) -> None:
    board = _board()
    service = RemoteGameManagerService("r1", 0, board)
    assert board.turn_number == 1

    _receive(
        service,
        {"type": "STATE_DELTA", "changes": {"current_state": "StateMonster", "turn_number": 1}},
    )
    assert isinstance(service.state(), StateMonster)
    assert board.turn_number == 1

    _receive(
        service,
        {"type": "STATE_DELTA", "changes": {"current_state": "StateRollDice", "turn_number": 2}},
    )
    assert isinstance(service.state(), StateRollDice)
    assert board.turn_number == 2

    _receive(
        service,
        {"type": "STATE_DELTA", "changes": {"current_state": "StateRollDice", "turn_number": 2}},
    )
    assert board.turn_number == 2


def test_restarted_game_uses_turn_number_from_the_server_snapshot(bridge: MagicMock) -> None:
    board = _board()
    service = RemoteGameManagerService("r1", 0, board)
    board.set_turn_number(5)

    _receive(
        service,
        {
            "type": "FULL_STATE",
            "state": {"current_state": "StateRollDice", "level": 0, "round": 1, "turn_number": 1},
        },
    )

    assert board.turn_number == 1


def test_delta_updates_action_history_when_actions_are_added_and_removed(bridge: MagicMock) -> None:
    board = _board()
    service = RemoteGameManagerService("r1", 0, board)
    _receive(
        service,
        {
            "type": "FULL_STATE",
            "state": {
                "current_state": "StatePlayer",
                "level": 0,
                "round": 0,
                "past_actions": {"0": {"reversible": True, "player": 0}},
                "monsters": {str(index): {} for index, _ in enumerate(board.current_map.monsters)},
            },
        },
    )

    _receive(
        service,
        {
            "type": "STATE_DELTA",
            "changes": {
                "turn_number": 7,
                "past_actions": {"1": {"reversible": True, "player": 1}},
            },
        },
    )
    assert board.turn_number == 7
    assert service.can_reverse(1, 1)
    assert not service.can_reverse(0)

    _receive(
        service,
        {"type": "STATE_DELTA", "changes": {"removed_action": ["1"]}},
    )
    assert service.can_reverse(0)


def test_delta_replaces_an_action_reused_at_the_same_index(bridge: MagicMock) -> None:
    board = _board()
    service = RemoteGameManagerService("r1", 0, board)
    _receive(
        service,
        {
            "type": "FULL_STATE",
            "state": {
                "current_state": "StatePlayer",
                "level": 0,
                "round": 0,
                "past_actions": {"0": {"reversible": True, "player": 0}},
                "monsters": {str(index): {} for index, _ in enumerate(board.current_map.monsters)},
            },
        },
    )

    _receive(
        service,
        {
            "type": "STATE_DELTA",
            "changes": {"past_actions": {"0": {"reversible": True, "player": 1}}},
        },
    )
    assert service.can_reverse(1, 1)
    assert not service.can_reverse(0, 1)


def test_delta_removes_multiple_actions_from_the_end_of_the_history(bridge: MagicMock) -> None:
    board = _board()
    service = RemoteGameManagerService("r1", 0, board)
    _receive(
        service,
        {
            "type": "FULL_STATE",
            "state": {
                "current_state": "StatePlayer",
                "level": 0,
                "round": 0,
                "past_actions": {
                    "0": {"reversible": True, "player": 0},
                    "1": {"reversible": True, "player": 0},
                    "2": {"reversible": True, "player": 0},
                },
                "monsters": {str(index): {} for index, _ in enumerate(board.current_map.monsters)},
            },
        },
    )

    _receive(
        service,
        {
            "type": "STATE_DELTA",
            "changes": {"removed_action": ["0", "1", "2"]},
        },
    )
    assert not service.can_reverse(0)


def test_reverse_is_sent_to_the_server(bridge: MagicMock) -> None:
    service = RemoteGameManagerService("r1", 0, _board())

    service.reverse(2)

    bridge.send.assert_called_once_with({"action": "REVERSE", "number": 2})
