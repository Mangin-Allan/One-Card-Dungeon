from ctypes import ArgumentError
from unittest.mock import Mock

import pytest
from utils.create_map import sample_board

from ocd_lib.managers.GameManager import GameManager
from ocd_lib.state.StateRollDice import StateRollDice


def make_game_manager():
    board = sample_board()
    manager = GameManager(
        board=board,
        loader_new_game=Mock(),
        loader_maps=Mock(),
        saver=Mock(),
        player_manager=Mock(),
        monster_manager=Mock(),
        grid_loader=Mock(),
    )
    return manager, board


def test_initializes_with_a_roll_dice_state():
    board = sample_board()

    manager = GameManager(
        board,
        Mock(),
        Mock(),
        Mock(),
        Mock(),
        Mock(),
        Mock(),
    )

    assert isinstance(manager.state,StateRollDice)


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
    manager, board = make_game_manager()
    board.createMap(0)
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
    manager, _ = make_game_manager()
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
    board.createMap(0)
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
    board.createMap(0)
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