import json
from ctypes import ArgumentError
from pathlib import Path
from unittest.mock import Mock

import pytest
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StateRollDice import StateRollDice
from utils.create_map import sample_player

GRID_PATH = str(Path(__file__).resolve().parents[1] / "loader" / "grid.json")


def make_game_manager():
    players = [sample_player()]
    manager = GameManager.new_game(GRID_PATH, players)
    return manager, manager.board


def test_initializes_with_a_roll_dice_state():
    manager = GameManager.new_game(GRID_PATH, [sample_player()])

    assert isinstance(manager.state, StateRollDice)
    assert manager.turn_number == 1


def test_turn_number_advances_when_a_new_dice_phase_starts():
    manager, _ = make_game_manager()
    current_state = Mock()
    current_state.next.return_value = StateRollDice
    manager.state = current_state

    manager.next()

    assert manager.turn_number == 2


def test_turn_number_does_not_advance_between_other_states():
    manager, _ = make_game_manager()
    current_state = Mock()
    current_state.next.return_value = StateRollDice
    manager.state = StateRollDice(manager.board)

    manager.next()

    assert manager.turn_number == 1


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


def test_next_advances_the_board_turn_when_monsters_start():
    manager, board = make_game_manager()
    manager.state = Mock()
    manager.state.next.return_value = StateMonster

    manager.next()

    assert board.turn_number == 2


def test_next_does_not_advance_the_board_turn_after_monsters():
    manager, board = make_game_manager()
    manager.state = StateMonster(board)

    manager.next()

    assert board.turn_number == 1


def test_next_advances_the_board_turn_when_a_new_level_starts():
    manager, board = make_game_manager()
    manager.state = StateEndLvl(board)

    manager.next()

    assert board.turn_number == 2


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


def test_can_reverse_delegates_to_the_current_state():
    manager, _ = make_game_manager()
    state = Mock()
    state.can_reverse.return_value = True
    manager.state = state

    assert manager.can_reverse(1, 2)

    state.can_reverse.assert_called_once_with(1, 2)


def test_reverse_delegates_to_the_current_state_and_board():
    manager, board = make_game_manager()
    state = Mock()
    manager.state = state

    manager.reverse(2)

    state.reverse.assert_called_once_with(board, 2)


BOARD_PATH = Path(__file__).resolve().parents[1] / "loader" / "board.json"


def test_loading_a_saved_game_resumes_on_the_saved_level():
    saved = json.loads(BOARD_PATH.read_text(encoding="utf-8"))
    saved["current_map_index"] = 1
    saved["players"] = saved["players"][:1]

    manager = GameManager.from_save(json.dumps(saved))

    assert manager.board.current_map_index == 1


def test_a_saved_game_can_be_loaded_back():
    manager, board = make_game_manager()
    board.players[0].hp = 3
    manager.turn_number = 8

    loaded = GameManager.from_save(manager.serialise())

    assert loaded.board.current_map_index == board.current_map_index
    assert loaded.board.players[0].hp == 3
    assert loaded.board.players[0].name == board.players[0].name
    assert loaded.turn_number == 8


def test_a_legacy_save_without_a_turn_number_starts_at_turn_one():
    saved_data = json.loads(make_game_manager()[0].serialise())
    del saved_data["turn_number"]

    loaded = GameManager.from_save(json.dumps(saved_data))

    assert loaded.turn_number == 1


def test_a_saved_game_resumes_with_the_entities_where_they_were():
    manager, board = make_game_manager()
    current_map = board.current_map
    assert current_map is not None
    player, monster = current_map.players[0], current_map.monsters[0]
    player.posx, player.posy = 2, 3
    monster.posx, monster.posy, monster.hp = 1, 2, 1

    loaded_map = GameManager.from_save(manager.serialise()).board.current_map

    assert loaded_map is not None
    assert (loaded_map.players[0].posx, loaded_map.players[0].posy) == (2, 3)
    assert [(m.posx, m.posy, m.hp) for m in loaded_map.monsters] == [(1, 2, 1)]


TWO_PLAYER_PATH = Path(__file__).resolve().parents[3] / "src" / "ocd_lib" / "loaders" / "difficultyLevel" / "twoPlayer" / "DifficultyMapEasy.json"


def test_a_two_player_game_resumes_without_the_monsters_already_killed():
    manager = GameManager.new_game(str(TWO_PLAYER_PATH), [sample_player(), sample_player()])
    current_map = manager.board.current_map
    assert current_map is not None
    left, right = current_map.players
    left.posx, left.posy = 1, 6
    right.posx, right.posy = 5, 6
    killed = current_map.monsters[0]
    current_map.monsters.remove(killed)
    remaining = [(m.posx, m.posy, m.hp) for m in current_map.monsters]

    loaded_map = GameManager.from_save(manager.serialise()).board.current_map

    assert loaded_map is not None
    assert [(p.posx, p.posy) for p in loaded_map.players] == [(1, 6), (5, 6)]
    assert [(m.posx, m.posy, m.hp) for m in loaded_map.monsters] == remaining


def test_a_two_player_game_resumes_with_the_survivor_only():
    manager = GameManager.new_game(str(TWO_PLAYER_PATH), [sample_player(), sample_player()])
    current_map = manager.board.current_map
    assert current_map is not None
    dead, survivor = current_map.players
    manager.board.players.remove(dead)
    current_map.players.remove(dead)
    survivor.posx, survivor.posy = 4, 4

    loaded_map = GameManager.from_save(manager.serialise()).board.current_map

    assert loaded_map is not None
    assert [(p.posx, p.posy) for p in loaded_map.players] == [(4, 4)]
