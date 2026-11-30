from importlib.resources import files
from typing import Any
from unittest.mock import MagicMock, call

import ocd_app.services.RemoteGameManagerService as remote_module
import pytest
from ocd_app.services.RemoteGameManagerService import RemoteGameManagerService
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.actions.player_actions.WitchAction import WitchAction
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Board import Board
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StateRollDice import StateRollDice


@pytest.fixture
def bridge(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """The connection to the game server, replaced so no server is needed."""
    bridge = MagicMock()
    monkeypatch.setattr(remote_module, "WebSocketBridge", MagicMock(return_value=bridge))
    return bridge


@pytest.fixture(autouse=True)
def background_now(monkeypatch: pytest.MonkeyPatch) -> None:
    """The jobs sent to a thread (leaving the game) run at once, so the tests can check them."""
    monkeypatch.setattr(RemoteGameManagerService, "start_thread", staticmethod(lambda job: job()))


def test_leaving_does_not_wait_for_the_server(bridge: MagicMock, monkeypatch: pytest.MonkeyPatch) -> None:
    # Waiting for the answer of the server would freeze the game: it is done in a thread.
    jobs: list[Any] = []
    monkeypatch.setattr(RemoteGameManagerService, "start_thread", staticmethod(jobs.append))
    service = RemoteGameManagerService("r1", 0, MagicMock())

    service.leave()

    bridge.send_and_wait.assert_not_called()
    assert len(jobs) == 1
    jobs[0]()
    assert [c[0] for c in bridge.method_calls[-2:]] == ["send_and_wait", "close"]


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


def test_a_cut_connection_waits_for_the_reconnection(bridge: MagicMock) -> None:
    """A network cut is not the end of the game: the connection comes back by itself."""
    service = RemoteGameManagerService("r1", 1, MagicMock())
    updated = MagicMock()
    service.set_on_state_updated(updated)

    service._on_connection_cut()

    assert service.has_ended is False
    assert service.is_reconnecting is True
    updated.assert_called_once_with()

    service._on_connection_back()
    assert service.is_reconnecting is False


def test_a_connection_lost_for_good_ends_the_game(bridge: MagicMock) -> None:
    service = RemoteGameManagerService("r1", 1, MagicMock())
    updated = MagicMock()
    service.set_on_state_updated(updated)
    service._on_connection_cut()

    service._on_connection_closed()

    assert service.has_ended is True
    assert service.is_reconnecting is False


def test_leaving_tells_the_server_before_closing(bridge: MagicMock) -> None:
    """
    LEAVE: the server sends the other player to the menu at once, without waiting for a return.

    It is sent waiting for the server to get it: only queued (emit), it was lost by the closing
    connection, and the server took the exit for a crash (30 s before ending the game).
    """
    service = RemoteGameManagerService("r1", 0, MagicMock())
    updated = MagicMock()
    service.set_on_state_updated(updated)

    service.leave()
    service._on_connection_cut()
    service._on_connection_closed()

    assert bridge.mock_calls[-2:] == [call.send_and_wait({"action": "LEAVE"}), call.close()]
    updated.assert_not_called()


def test_the_game_connection_comes_back_after_a_cut(monkeypatch: pytest.MonkeyPatch) -> None:
    bridge_class = MagicMock()
    monkeypatch.setattr(remote_module, "WebSocketBridge", bridge_class)

    service = RemoteGameManagerService("r1", 0, MagicMock())

    kwargs = bridge_class.call_args.kwargs
    assert kwargs["reconnection"] is True
    assert kwargs["reconnection_attempts"] > 0  # then the game is over: the server has ended it
    assert kwargs["on_disconnect"] == service._on_connection_cut
    assert kwargs["on_connect"] == service._on_connection_back
    assert kwargs["on_closed"] == service._on_connection_closed


# --- the board follows the server, without playing the game itself ---------------------------


def _two_player_board() -> Board:
    path = str(files("ocd_lib.loaders.difficultyLevel.twoPlayer").joinpath("DifficultyMapEasy.json"))
    players = [PlayerFactory.create_default("Witch"), PlayerFactory.create_default("Ranger")]
    return GameManager.new_game(path, players).board


def _receive(service: RemoteGameManagerService, msg: dict[str, Any]) -> None:
    service._on_server_message(msg)
    service.consume_dirty()


def _positions(board: Board) -> list[tuple[int, int, int]]:
    assert board.current_map is not None
    return [(m.posx, m.posy, m.hp) for m in board.current_map.monsters]


def test_a_new_level_from_the_server_is_the_level_shown(bridge: MagicMock) -> None:
    """The client doesn't create the next map itself when the server enters StateEndLvl."""
    board = _two_player_board()
    service = RemoteGameManagerService("r1", 0, board)

    _receive(service, {"type": "FULL_STATE", "state": {"current_state": {"type": "StateEndLvl"}, "level": 1}})

    assert board.current_map_index == 1
    assert isinstance(service.state(), StateEndLvl)


def test_the_monsters_only_move_when_the_server_moves_them(bridge: MagicMock) -> None:
    board = _two_player_board()
    service = RemoteGameManagerService("r1", 0, board)
    before = _positions(board)
    hp_before = [p.hp for p in board.players]

    _receive(service, {"type": "STATE_DELTA", "changes": {"current_state": {"type": "StateMonster"}}})

    assert isinstance(service.state(), StateMonster)
    assert _positions(board) == before
    assert [p.hp for p in board.players] == hp_before


def test_a_dead_monster_removed_by_the_server_is_the_one_removed(bridge: MagicMock) -> None:
    """The monsters keep their key: the others don't take the place of the dead one."""
    board = _two_player_board()
    assert board.current_map is not None
    service = RemoteGameManagerService("r1", 0, board)
    first, *others = board.current_map.monsters
    others_before = [(m.posx, m.posy) for m in others]

    _receive(service, {"type": "STATE_DELTA", "changes": {"monsters": {"0": {"hp": 0}}}})
    _receive(service, {"type": "STATE_DELTA", "changes": {"removed_monsters": ["0"]}})

    assert first not in board.current_map.monsters
    assert board.current_map.monsters == others
    assert [(m.posx, m.posy) for m in others] == others_before

    _receive(service, {"type": "STATE_DELTA", "changes": {"monsters": {"1": {"posx": 0}}}})
    assert others[0].posx == 0


def test_the_skill_and_its_state_go_through_the_server(bridge: MagicMock) -> None:
    board = _two_player_board()
    service = RemoteGameManagerService("r1", 0, board)

    service.execute(WitchAction(0))
    service.execute(RangerAction(1, 2))
    service.execute(AssignDiceAction(1, None, 0, 1))

    assert bridge.send.call_args_list == [
        call({"action": "SKILL"}),
        call({"action": "SKILL", "energy_dice_index": 2}),
        call({"action": "ASSIGN_DICE", "move_dice_index": None, "attack_dice_index": 0, "defense_dice_index": 1}),
    ]
    _receive(service, {"type": "STATE_DELTA", "changes": {
        "players": {"0": {"skill_available": False}, "1": {"range_total": 7}},
        "rewarded_players": [1],
    }})
    assert board.players[0].skill_available is False
    assert board.players[1].range_total == 7
    assert service.rewarded_players == [1]


def test_a_restarted_game_creates_its_map_again_on_the_same_level(bridge: MagicMock) -> None:
    board = _two_player_board()
    assert board.current_map is not None
    service = RemoteGameManagerService("r1", 0, board)
    _receive(service, {"type": "FULL_STATE", "state": {"current_state": "StateGameOver", "level": 0, "round": 0}})
    old_map = board.current_map

    service.restart()
    bridge.send.assert_called_once_with({"action": "RESTART"})
    _receive(service, {"type": "FULL_STATE", "state": {"current_state": "StateRollDice", "level": 0, "round": 1}})

    assert board.current_map is not old_map
    assert board.current_map_index == 0
    assert isinstance(service.state(), StateRollDice)
