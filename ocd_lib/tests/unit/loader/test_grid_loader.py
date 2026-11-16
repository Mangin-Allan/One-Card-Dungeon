import json
from pathlib import Path

import pytest

from ocd_lib.loaders.GridLoader import GridLoader

TEST_DATA_PATH = Path(__file__).parent / "grid.json"
INVALID_GRID_DATA: list[object] = [
    {},
    {"grids": {}},
    {"grids": [None]},
    {"grids": [{"tiles": []}]},
    [],
    {"grids": [{"tiles": [3], "monster": {}}]},
    {"grids": [{"tiles": [[3]], "monster": {}}]},
]


def test_loads_all_grids_from_test_json():
    grids = GridLoader().load(str(TEST_DATA_PATH))

    assert len(grids) == 12
    assert all(len(grid.tiles) == 5 for grid in grids)
    assert all(len(row) == 5 for grid in grids for row in grid.tiles)


def test_loads_tiles_and_monster_attributes():
    grid = GridLoader().load(str(TEST_DATA_PATH))[0]

    assert grid.tiles[1][1].spawn_player is True
    assert grid.tiles[2][2].spawn_monster is True
    assert grid.tiles[0][0].walkable is False
    assert grid.tiles[1][2].walkable is True

    assert grid.monster.name == "Goblin"
    assert grid.monster.hp == 10
    assert grid.monster.move == 2
    assert grid.monster.attack == 2
    assert grid.monster.defense == 2
    assert grid.monster.range == 1


@pytest.mark.parametrize(
    "content",
    INVALID_GRID_DATA,
)
def test_rejects_invalid_grid_data(tmp_path: Path, content: object):
    json_path = tmp_path / "invalid.json"
    json_path.write_text(json.dumps(content), encoding="utf-8")

    with pytest.raises(TypeError):
        GridLoader().load(str(json_path))
