import pytest
from utils.create_map import sample_board, sample_tiles_bis

from ocd_lib.models.board.Board import Board


def test_create_map():
    board = sample_board()

    assert board.current_map is None

    board.createMap(1)

    assert board.current_map is not None
    assert len(board.current_map.grid.tiles) == len(sample_tiles_bis())



def test_create_map_rejects_an_unknown_level():
    board = sample_board()

    with pytest.raises(ValueError):
        board.createMap(len(board.grids))
    with pytest.raises(ValueError):
        board.createMap(-1)


def test_board_rejects_an_unknown_current_map_index():
    with pytest.raises(ValueError):
        Board(grids=sample_board().grids, players=[], current_map_index=5)
