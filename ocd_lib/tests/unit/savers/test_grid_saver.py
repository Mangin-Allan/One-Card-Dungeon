import json
from pathlib import Path

from utils.create_map import sample_grid, sample_grid_bis

from ocd_lib.savers.GridSaver import GridSaver

TEST_DATA_PATH = Path(__file__).parent / "grid.json"

def test_saver():
    grids = [
        sample_grid(),
        sample_grid_bis()
    ]

    receved_json = GridSaver().serialise(grids) 
    with open(TEST_DATA_PATH) as file:
        attended_json = file.read()

    assert json.loads(receved_json) == json.loads(attended_json)


