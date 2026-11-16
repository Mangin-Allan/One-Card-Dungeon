from pathlib import Path

import pytest
from utils.create_map import sample_grid, sample_player

from ocd_lib.factory.BoardFactory import BoardFactory
from ocd_lib.loaders.GridLoader import GridLoader

DIFFICULTY_DIR = (
    Path(__file__).parents[3]
    / "src"
    / "ocd_lib"
    / "loaders"
    / "difficultyLevel"
    / "onePlayer"
)


def test_create_new_game_keeps_grids_and_players():
    grids = [sample_grid(), sample_grid()]
    players = [sample_player()]

    board = BoardFactory.create_new_game(grids, players)

    assert board.grids == grids
    assert board.players == players
    assert board.current_map is None
    assert board.current_map_index is None


def test_create_new_game_rejects_no_grid():
    with pytest.raises(ValueError):
        BoardFactory.create_new_game([], [sample_player()])


def test_create_new_game_rejects_no_player():
    with pytest.raises(ValueError):
        BoardFactory.create_new_game([sample_grid()], [])


@pytest.mark.parametrize("name", ["Easy", "Medium", "Hard"])
def test_create_new_game_from_difficulty_json(name: str):
    grids = GridLoader().load(str(DIFFICULTY_DIR / f"DifficultyMap{name}.json"))

    board = BoardFactory.create_new_game(grids, [sample_player()])
    board.createMap(0)

    assert len(board.grids) == len(grids) > 0
    assert board.current_map is not None
