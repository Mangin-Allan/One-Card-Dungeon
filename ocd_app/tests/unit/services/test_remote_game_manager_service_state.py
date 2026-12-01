from importlib.resources import files
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import ocd_app.services.RemoteGameManagerService as remote_module
import pytest
from ocd_api_websocket.realtime.StateSerializer import StateSerializer
from ocd_app.services.RemoteGameManagerService import RemoteGameManagerService
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StatePlayer import StatePlayer


@pytest.fixture
def bridge(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    bridge = MagicMock()
    monkeypatch.setattr(remote_module, "WebSocketBridge", MagicMock(return_value=bridge))
    return bridge


def _board() -> Board:
    path = str(files("ocd_lib.loaders.difficultyLevel.twoPlayer").joinpath("DifficultyMapEasy.json"))
    players = [PlayerFactory.create_default("Witch"), PlayerFactory.create_default("Ranger")]
    return GameManager.new_game(path, players).board


def _server_game(
    board: Board,
    actions: list[Any],
    state_type: type[AbcState] = StatePlayer,
) -> Any:
    state = state_type.__new__(state_type)
    state.past_actions = actions
    return SimpleNamespace(board=board, state=state)


def _receive_from_serializer(
    service: RemoteGameManagerService,
    serializer: StateSerializer,
    game: Any,
) -> dict[str, Any]:
    message = serializer.compute_delta(game)
    service._on_server_message(message)
    service.consume_dirty()
    return message


def test_full_state_uses_the_serializer_state_and_action_schema(bridge: MagicMock) -> None:
    board = _board()
    service = RemoteGameManagerService("r1", 0, board)
    serializer = StateSerializer()
    game = _server_game(board, [object(), MoveAction(0, 1, 1)])

    message = _receive_from_serializer(service, serializer, game)

    assert message["type"] == "FULL_STATE"
    assert message["state"]["current_state"] == "StatePlayer"
    assert isinstance(service.state(), StatePlayer)
    assert service.can_reverse(0, 1)
    assert not service.can_reverse(1, 1)
    assert not service.can_reverse(0)


def test_delta_updates_action_history_when_actions_are_added_and_removed(bridge: MagicMock) -> None:
    board = _board()
    service = RemoteGameManagerService("r1", 0, board)
    serializer = StateSerializer()
    actions = [MoveAction(0, 1, 1)]
    game = _server_game(board, actions)
    _receive_from_serializer(service, serializer, game)

    actions.append(MoveAction(1, 2, 2))
    added = _receive_from_serializer(service, serializer, game)
    assert added["changes"]["past_actions"] == {
        "1": {"reversible": True, "player": 1}
    }
    assert service.can_reverse(1, 1)
    assert not service.can_reverse(0)

    actions.pop()
    removed = _receive_from_serializer(service, serializer, game)
    assert removed["changes"]["removed_action"] == ["1"]
    assert service.can_reverse(0)


def test_delta_replaces_an_action_reused_at_the_same_index(bridge: MagicMock) -> None:
    board = _board()
    service = RemoteGameManagerService("r1", 0, board)
    serializer = StateSerializer()
    actions = [MoveAction(0, 1, 1)]
    game = _server_game(board, actions)
    _receive_from_serializer(service, serializer, game)

    actions[0] = MoveAction(1, 2, 2)
    replaced = _receive_from_serializer(service, serializer, game)

    assert replaced["changes"]["past_actions"] == {
        "0": {"reversible": True, "player": 1}
    }
    assert service.can_reverse(1, 1)
    assert not service.can_reverse(0, 1)


def test_delta_removes_multiple_actions_from_the_end_of_the_history(bridge: MagicMock) -> None:
    board = _board()
    service = RemoteGameManagerService("r1", 0, board)
    serializer = StateSerializer()
    actions = [MoveAction(0, 1, 1), MoveAction(0, 2, 2), MoveAction(0, 3, 3)]
    game = _server_game(board, actions)
    _receive_from_serializer(service, serializer, game)

    actions.clear()
    removed = _receive_from_serializer(service, serializer, game)

    assert removed["changes"]["removed_action"] == ["0", "1", "2"]
    assert not service.can_reverse(0)


def test_reverse_is_sent_to_the_server(bridge: MagicMock) -> None:
    service = RemoteGameManagerService("r1", 0, _board())

    service.reverse(2)

    bridge.send.assert_called_once_with({"action": "REVERSE", "number": 2})
