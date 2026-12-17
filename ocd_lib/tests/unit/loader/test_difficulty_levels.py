from pathlib import Path

import pytest
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.models.board.Map import Map
from utils.create_map import sample_player

LEVELS_DIR = Path(__file__).parents[3] / "src" / "ocd_lib" / "loaders" / "difficultyLevel"
CASES = [
    # (folder, number of players, board size)
    ("onePlayer", 1, 5),
    ("twoPlayer", 2, 7),
]
DIFFICULTIES = ["Easy", "Medium", "Hard"]


@pytest.mark.parametrize("name", DIFFICULTIES)
@pytest.mark.parametrize(("folder", "player_count", "size"), CASES)
def test_every_level_fits_its_mode(folder: str, player_count: int, size: int, name: str):
    grids = GridLoader().load(str(LEVELS_DIR / folder / f"DifficultyMap{name}.json"))

    assert len(grids) == 12
    for grid in grids:
        assert len(grid.tiles) == size
        assert all(len(row) == size for row in grid.tiles)

        spawns = sum(tile.spawn_player for row in grid.tiles for tile in row)
        assert spawns == player_count

        # Map raises if a player has no spawn tile
        game_map = Map(grid, [sample_player() for _ in range(player_count)])  # type: ignore
        assert len(game_map.players) == player_count
        assert len(game_map.monsters) >= 1


@pytest.mark.parametrize("name", DIFFICULTIES)
@pytest.mark.parametrize("folder", [folder for folder, _, _ in CASES])
def test_nothing_spawns_in_a_wall(folder: str, name: str):
    grids = GridLoader().load(str(LEVELS_DIR / folder / f"DifficultyMap{name}.json"))

    walled_spawns = [
        (level, col, row)
        for level, grid in enumerate(grids)
        for row, tiles in enumerate(grid.tiles)
        for col, tile in enumerate(tiles)
        if not tile.walkable and (tile.spawn_monster or tile.spawn_player)
    ]
    assert walled_spawns == []
