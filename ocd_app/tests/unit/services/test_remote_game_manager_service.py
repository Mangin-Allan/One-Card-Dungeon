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
