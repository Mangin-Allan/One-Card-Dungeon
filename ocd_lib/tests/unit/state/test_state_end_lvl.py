import pytest
from utils.create_map import sample_board

from ocd_lib.actions.interfaces.IEndLvlAction import IEndLVLAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Map import Map
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateRollDice import StateRollDice


class MockEndLvlAction(IEndLVLAction):
    def execute(self, map: Map) -> None:
        return

class MockIAction(IAction):
    def execute(self, map: Map) -> None:
        return


def test_execute_creates_the_next_map():
    board = sample_board()
    board.createMap(0)

    StateEndLvl(board)

    assert board.current_map_index == 1
    assert board.current_map is not None


def test_rejects_non_end_level_actions():
    board = sample_board()
    board.createMap(0)
    state = StateEndLvl(board)

    assert not state.isValidAction(MockIAction())

def test_reard_only_one_player():
    board = sample_board()
    board.createMap(0)
    state = StateEndLvl(board)

    assert state.isValidAction(MockEndLvlAction(0))

    state.after_action_execution(board, MockEndLvlAction(0))
    assert not state.isValidAction(MockEndLvlAction(0))


def test_next_state_is_roll_dice():
    board = sample_board()
    board.createMap(0)

    assert StateEndLvl(board).next(board) is StateRollDice


def test_execute_requires_a_current_map():
    with pytest.raises(ValueError, match="current map is empty"):
        StateEndLvl(sample_board())
