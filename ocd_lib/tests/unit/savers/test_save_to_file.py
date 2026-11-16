import json
from pathlib import Path

from utils.create_map import sample_board

from ocd_lib.savers.BoardSaver import BoardSaver
from ocd_lib.savers.GridSaver import GridSaver


def test_board_saver_writes_the_serialised_board(tmp_path: Path):
    board = sample_board()
    path = tmp_path / "board.json"

    BoardSaver().save(str(path), board)

    assert json.loads(path.read_text(encoding="utf-8")) == json.loads(BoardSaver().serialise(board))


def test_grid_saver_writes_the_serialised_grids(tmp_path: Path):
    grids = sample_board().grids
    path = tmp_path / "grids.json"

    GridSaver().save(str(path), grids)

    assert json.loads(path.read_text(encoding="utf-8")) == json.loads(GridSaver().serialise(grids))
