import json
from pathlib import Path

from ocd_lib.savers.BoardSaver import BoardSaver
from utils.create_map import sample_board

TEST_DATA_PATH = Path(__file__).parent / "board.json"

def test_saver():
    board = sample_board()

    receved_json = BoardSaver().serialise(board) 
    with open(TEST_DATA_PATH) as file:
        attended_json = file.read()

    a = json.loads(receved_json) 
    b = json.loads(attended_json)
    assert a == b




def test_saver_writes_the_monsters_of_the_current_map():
    board = sample_board()
    board.createMap(0)
    assert board.current_map is not None
    monster = board.current_map.monsters[0]
    monster.posx, monster.posy, monster.hp = 3, 1, 2

    saved = json.loads(BoardSaver().serialise(board))

    assert saved["monsters"] == [{"posx": 3, "posy": 1, "hp": 2}]


def test_saver_writes_the_board_turn_number():
    board = sample_board()
    board.set_turn_number(7)

    saved = json.loads(BoardSaver().serialise(board))

    assert saved["turn_number"] == 7
