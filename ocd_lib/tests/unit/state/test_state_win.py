import pytest
from utils.create_map import sample_board

from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.state.StateWin import StateWin


def test_no_action_valid():
    board = sample_board()
    board.createMap(0)
    state = StateWin(board)

    assert state.isValidAction(AttackAction(0, 0)) is False


def test_next_state_raises_game_over_error():
    board = sample_board()

    with pytest.raises(ValueError, match="game is now over"):
        StateWin(board).next(board)
