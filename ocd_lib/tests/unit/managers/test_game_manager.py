from ctypes import ArgumentError
import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.state.StateRollDice import StateRollDice
from utils.create_map import sample_player

GRID_PATH = str(Path(__file__).resolve().parents[1] / "loader" / "grid.json")


def make_game_manager():
    players = [sample_player()]
    manager = GameManager(GRID_PATH, players)
    return manager, manager.board


def test_initializes_with_a_roll_dice_state():
    manager = GameManager(GRID_PATH, [sample_player()])

    assert isinstance(manager.state, StateRollDice)


def test_next_builds_and_stores_the_state():
    manager, _ = make_game_manager()
    current_state = Mock()
    next_state_type = Mock()
    next_state = Mock()
    next_state_type.return_value = next_state
    manager.state = current_state

    current_state.next.return_value = next_state_type

    manager.next()

    current_state.next.assert_called_once_with(manager.board)
    next_state_type.assert_called_once_with(manager.board)
    assert manager.state is next_state


def test_execute_rejects_an_invalid_action_without_executing_it():
    manager, _ = make_game_manager()
    state = Mock()
    state.isValidAction.return_value = False
    action = Mock()
    manager.state = state

    with pytest.raises(ArgumentError, match="Can't execute this action right now"):
        manager.execute(action)

    state.isValidAction.assert_called_once_with(action)
    action.execute.assert_not_called()
    state.after_action_execution.assert_not_called()


def test_execute_rejects_a_valid_action_without_a_current_map():
    manager, board = make_game_manager()
    board._current_map = None
    state = Mock()
    state.isValidAction.return_value = True
    action = Mock()
    manager.state = state

    with pytest.raises(RuntimeError, match="board dosn't have a current map"):
        manager.execute(action)

    state.isValidAction.assert_called_once_with(action)
    action.execute.assert_not_called()
    state.after_action_execution.assert_not_called()


def test_execute_executes_the_action_on_the_current_map_and_notifies_state():
    manager, board = make_game_manager()
    state = Mock()
    state.isValidAction.return_value = True
    action = Mock()
    manager.state = state

    manager.execute(action)

    state.isValidAction.assert_called_once_with(action)
    action.execute.assert_called_once_with(board.current_map)
    state.after_action_execution.assert_called_once_with(board, action)


def test_execute_does_not_notify_state_when_action_execution_fails():
    manager, board = make_game_manager()
    state = Mock()
    state.isValidAction.return_value = True
    action = Mock()
    error = RuntimeError("action failed")
    action.execute.side_effect = error
    manager.state = state

    with pytest.raises(RuntimeError, match="action failed"):
        manager.execute(action)

    action.execute.assert_called_once_with(board.current_map)
    state.after_action_execution.assert_not_called()

BOARD_PATH = Path(__file__).resolve().parents[1] / "loader" / "board.json"


def test_loading_a_saved_game_resumes_on_the_saved_level(tmp_path: Path):
    saved = json.loads(BOARD_PATH.read_text(encoding="utf-8"))
    saved["current_map_index"] = 1
    saved["players"] = saved["players"][:1]
    save_path = tmp_path / "save.json"
    save_path.write_text(json.dumps(saved), encoding="utf-8")

    manager = GameManager(str(save_path), None)

    assert manager.board.current_map_index == 1


def test_a_saved_game_can_be_loaded_back(tmp_path: Path):
    manager, board = make_game_manager()
    board.players[0].hp = 3
    save_path = tmp_path / "save.json"

    manager.save(str(save_path))
    loaded = GameManager(str(save_path), None)

    assert loaded.board.current_map_index == board.current_map_index
    assert loaded.board.players[0].hp == 3
    assert loaded.board.players[0].name == board.players[0].name


def test_a_saved_game_resumes_with_the_entities_where_they_were(tmp_path: Path):
    manager, board = make_game_manager()
    current_map = board.current_map
    assert current_map is not None
    player, monster = current_map.players[0], current_map.monsters[0]
    player.posx, player.posy = 2, 3
    monster.posx, monster.posy, monster.hp = 1, 2, 1
    save_path = tmp_path / "save.json"

    manager.save(str(save_path))
    loaded_map = GameManager(str(save_path), None).board.current_map

    assert loaded_map is not None
    assert (loaded_map.players[0].posx, loaded_map.players[0].posy) == (2, 3)
    assert [(m.posx, m.posy, m.hp) for m in loaded_map.monsters] == [(1, 2, 1)]


TWO_PLAYER_PATH = Path(__file__).resolve().parents[3] / "src" / "ocd_lib" / "loaders" / "difficultyLevel" / "twoPlayer" / "DifficultyMapEasy.json"


def test_a_two_player_game_resumes_without_the_monsters_already_killed(tmp_path: Path):
    manager = GameManager(str(TWO_PLAYER_PATH), [sample_player(), sample_player()])
    current_map = manager.board.current_map
    assert current_map is not None
    left, right = current_map.players
    left.posx, left.posy = 1, 6
    right.posx, right.posy = 5, 6
    killed = current_map.monsters[0]
    current_map.monsters.remove(killed)
    remaining = [(m.posx, m.posy, m.hp) for m in current_map.monsters]
    save_path = tmp_path / "save.json"

    manager.save(str(save_path))
    loaded_map = GameManager(str(save_path), None).board.current_map

    assert loaded_map is not None
    assert [(p.posx, p.posy) for p in loaded_map.players] == [(1, 6), (5, 6)]
    assert [(m.posx, m.posy, m.hp) for m in loaded_map.monsters] == remaining


def test_a_two_player_game_resumes_with_the_survivor_only(tmp_path: Path):
    manager = GameManager(str(TWO_PLAYER_PATH), [sample_player(), sample_player()])
    current_map = manager.board.current_map
    assert current_map is not None
    dead, survivor = current_map.players
    manager.board.players.remove(dead)
    current_map.players.remove(dead)
    survivor.posx, survivor.posy = 4, 4
    save_path = tmp_path / "save.json"

    manager.save(str(save_path))
    loaded_map = GameManager(str(save_path), None).board.current_map

    assert loaded_map is not None
    assert [(p.posx, p.posy) for p in loaded_map.players] == [(4, 4)]
