import json
from pathlib import Path

from savers.BoardSaver import BoardSaver
from utils.create_map import sample_board

TEST_DATA_PATH = Path(__file__).parent / "board.json"

def test_saver():
    board = sample_board()

    receved_json = BoardSaver().serialise(board) 
    with open(TEST_DATA_PATH) as file:
        attended_json = file.read()

    assert json.loads(receved_json) == json.loads(attended_json)


