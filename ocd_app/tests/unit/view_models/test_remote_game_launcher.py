import json
from pathlib import Path
from unittest.mock import MagicMock, Mock

import ocd_app.view_models.RemoteGameLauncher as launcher_module
import pytest
from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_app.view_models.RemoteGameLauncher import RemoteGameLauncher
from ocd_lib.factory.PlayerFactory import PlayerFactory

TWO_PLAYER_MAP = (
    Path(__file__).resolve().parents[4]
    / "ocd_lib" / "src" / "ocd_lib" / "loaders" / "difficultyLevel" / "twoPlayer" / "DifficultyMapEasy.json"
)


@pytest.fixture
def remote(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """The connection to the game server, replaced so no server is needed."""
    remote = MagicMock()
    monkeypatch.setattr(launcher_module, "RemoteGameManagerService", remote)
    return remote


def test_a_loaded_game_is_built_from_the_save_of_the_game_server(remote: MagicMock) -> None:
    players = [PlayerFactory.create_default("PlayerBase"), PlayerFactory.create_default("PlayerBase")]
    save_json = LibGameManagerService.new_game(str(TWO_PLAYER_MAP), players, "r1").serialise()
    navigation = Mock()
    event = {"room_id": "r2", "player_index": 1, "save_data": json.loads(save_json)}

    assert RemoteGameLauncher.open_saved_game(navigation, event, 7) is True

    kwargs = remote.call_args.kwargs
    assert (kwargs["room_id"], kwargs["player_index"]) == ("r2", 1)
    assert len(kwargs["initial_board"].current_map.players) == 2
    assert remote.return_value.save_id == 7
    navigation.goto.assert_called_once()


def test_a_game_without_its_save_is_not_opened(remote: MagicMock) -> None:
    navigation = Mock()

    assert RemoteGameLauncher.open_saved_game(navigation, {"room_id": "r2", "player_index": 0}) is False

    remote.assert_not_called()
    navigation.goto.assert_not_called()
