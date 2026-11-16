import json
from pathlib import Path

from utils.create_map import sample_board

from ocd_lib.savers.BoardSaver import BoardSaver

TEST_DATA_PATH = Path(__file__).parent / "board.json"

def test_saver():
    board = sample_board()

    receved_json = BoardSaver().serialise(board) 
    with open(TEST_DATA_PATH) as file:
        attended_json = file.read()

    a = json.loads(receved_json) 
    b = json.loads(attended_json)
    assert a == b


