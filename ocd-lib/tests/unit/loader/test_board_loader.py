from pathlib import Path

from loader.BoardLoader import BoardLoader

TEST_DATA_PATH = Path(__file__).parent / "board.json"

def test_loads_board_and_reuses_grid_loader():
    board = BoardLoader().load(str(TEST_DATA_PATH))

    assert len(board.grids) == 2
    assert board.currentMapIndex == 0
    assert board.grids[0].tiles[1][1].spawnPlayer is True
    assert board.grids[0].monster.name == "Goblin"
    assert board.grids[1].monster.name == "Orc"
    assert len(board.players) == 2
    assert board.players[0].name == "Barbare"
    assert board.players[1].name == "Ranger"
