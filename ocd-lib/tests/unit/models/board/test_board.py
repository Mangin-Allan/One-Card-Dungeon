from utils.create_map import sample_board, sample_tiles_bis


def test_create_map():
    board = sample_board()

    assert board.current_map is None

    board.createMap(1)

    assert board.current_map is not None
    assert len(board.current_map.grid.tiles) == len(sample_tiles_bis())

