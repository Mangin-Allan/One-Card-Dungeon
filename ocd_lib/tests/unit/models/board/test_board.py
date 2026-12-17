import pytest
from ocd_lib.models.board.Board import Board
from utils.create_map import sample_board, sample_tiles_bis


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


def test_turn_number_is_preserved_when_changing_levels_and_copying_board():
    board = sample_board()
    board.set_turn_number(4)
    clone = board.copy_for_simulation()

    board.createMap(0)
    clone.advance_turn()

    assert board.turn_number == 4
    assert clone.turn_number == 5


def test_board_rejects_an_unknown_current_map_index():
    with pytest.raises(ValueError):
        Board(grids=sample_board().grids, players=[], current_map_index=5)


def test_resume_map_puts_the_entities_back_where_they_were_saved():
    board = sample_board()
    board.players[0].posx, board.players[0].posy = 1, 1
    board.players[1].posx, board.players[1].posy = 0, 1

    board.resumeMap(0, [(0, 0, 4)])

    assert board.current_map is not None
    assert [(p.posx, p.posy) for p in board.current_map.players] == [(1, 1), (0, 1)]
    assert [(m.posx, m.posy, m.hp) for m in board.current_map.monsters] == [(0, 0, 4)]


def test_resume_map_brings_back_only_the_monsters_still_alive():
    board = sample_board()

    board.resumeMap(0, [])

    assert board.current_map is not None
    assert board.current_map.monsters == []
