from pathlib import Path

from loaders.BoardLoader import BoardLoader

TEST_DATA_PATH = Path(__file__).parent / "board.json"

def test_loads_board_and_reuses_grid_loader():
    board = BoardLoader().load(str(TEST_DATA_PATH))

    assert len(board.grids) == 2
    assert board.current_map_index == 0
    assert board.grids[0].tiles[1][1].spawn_player is True
    assert board.grids[0].monster.name == "Goblin"
    assert board.grids[1].monster.name == "Orc"
    assert len(board.players) == 2
    assert board.players[0].name == "Barbarian"
    assert board.players[1].name == "Ranger"
