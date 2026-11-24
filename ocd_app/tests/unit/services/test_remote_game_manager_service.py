from unittest.mock import MagicMock

import ocd_app.services.RemoteGameManagerService as remote_module
import pytest
from ocd_app.services.RemoteGameManagerService import RemoteGameManagerService


@pytest.fixture
def bridge(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """The connection to the game server, replaced so no server is needed."""
    bridge = MagicMock()
    monkeypatch.setattr(remote_module, "WebSocketBridge", MagicMock(return_value=bridge))
    return bridge


def test_the_game_ends_when_the_other_player_leaves(bridge: MagicMock) -> None:
    service = RemoteGameManagerService("r1", 1, MagicMock())
    updated = MagicMock()
    service.set_on_state_updated(updated)
    assert service.has_ended is False

    service._on_server_message({"type": "GAME_ENDED", "pseudo": "alice"})

    assert service.has_ended is True
    updated.assert_called_once_with()


def test_leaving_closes_the_connection(bridge: MagicMock) -> None:
    RemoteGameManagerService("r1", 0, MagicMock()).leave()

    bridge.close.assert_called_once_with()


def test_the_states_of_the_server_are_applied_by_the_game_loop_only(bridge: MagicMock) -> None:
    service = RemoteGameManagerService("r1", 0, MagicMock())
    updated = MagicMock()
    service.set_on_state_updated(updated)

    service._on_server_message({"type": "STATE_DELTA", "changes": {"active_player_index": 1}})

    updated.assert_called_once_with()
    assert service.active_player_index == 0
    service.consume_dirty()
    assert service.active_player_index == 1


def test_player_1_keeps_the_game_of_the_start_of_the_turn_for_its_autosave(bridge: MagicMock) -> None:
    service = RemoteGameManagerService("r1", 0, MagicMock())
    updated = MagicMock()
    service.set_on_state_updated(updated)
    assert service.turn_save() is None

    service._on_server_message({"type": "TURN_STARTED", "save_data": {"level": 2}})

    updated.assert_called_once_with()
    # Applied by the game loop, as the other states of the server.
    assert service.turn_save() is None
    assert service.consume_dirty() is True
    assert service.turn_save() == '{"level": 2}'


def test_a_lost_connection_ends_the_game(bridge: MagicMock) -> None:
    service = RemoteGameManagerService("r1", 1, MagicMock())
    updated = MagicMock()
    service.set_on_state_updated(updated)

    service._on_connection_lost()

    assert service.has_ended is True
    updated.assert_called_once_with()


def test_leaving_is_not_a_lost_connection(bridge: MagicMock) -> None:
    service = RemoteGameManagerService("r1", 0, MagicMock())
    updated = MagicMock()
    service.set_on_state_updated(updated)

    service.leave()
    service._on_connection_lost()

    updated.assert_not_called()


def test_the_game_connection_does_not_reconnect(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge_class = MagicMock()
    monkeypatch.setattr(remote_module, "WebSocketBridge", bridge_class)

    service = RemoteGameManagerService("r1", 0, MagicMock())

    kwargs = bridge_class.call_args.kwargs
    assert kwargs["reconnection"] is False
    assert kwargs["on_disconnect"] == service._on_connection_lost
