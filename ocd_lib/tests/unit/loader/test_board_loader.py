import json
from pathlib import Path

import pytest
from ocd_lib.loaders.BoardLoader import BoardLoader

TEST_DATA_PATH = Path(__file__).parent / "board.json"

def test_loads_board_and_reuses_grid_loader():
    board = BoardLoader().load(str(TEST_DATA_PATH))

    assert len(board.grids) == 2
    assert board.current_map_index == 0
    assert board.turn_number == 1
    assert board.grids[0].tiles[1][1].spawn_player is True
    assert board.grids[0].monster.name == "Goblin"
    assert board.grids[1].monster.name == "Orc"
    assert len(board.players) == 2
    assert board.players[0].name == "Barbarian"
    assert board.players[1].name == "Ranger"


def write_board(tmp_path: Path, **changes: object) -> str:
    data = json.loads(TEST_DATA_PATH.read_text(encoding="utf-8"))
    data.update(changes)
    path = tmp_path / "board.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def test_rejects_a_file_that_is_not_an_object(tmp_path: Path):
    path = tmp_path / "list.json"
    path.write_text("[]", encoding="utf-8")

    with pytest.raises(TypeError):
        BoardLoader().load(str(path))


@pytest.mark.parametrize("players", [None, {}, "Barbarian"])
def test_rejects_players_that_are_not_a_list(tmp_path: Path, players: object):
    with pytest.raises(TypeError):
        BoardLoader().load(write_board(tmp_path, players=players))


@pytest.mark.parametrize("index", ["0", 1.5, True, []])
def test_rejects_a_current_map_index_that_is_not_an_integer(tmp_path: Path, index: object):
    with pytest.raises(TypeError):
        BoardLoader().load(write_board(tmp_path, current_map_index=index))


def test_accepts_a_board_without_current_map(tmp_path: Path):
    board = BoardLoader().load(write_board(tmp_path, current_map_index=None))

    assert board.current_map_index is None


def test_loads_the_saved_turn_number(tmp_path: Path):
    board = BoardLoader().load(write_board(tmp_path, turn_number=9))

    assert board.turn_number == 9


@pytest.mark.parametrize("turn_number", [0, -1, True, 1.5, "2", None])
def test_rejects_an_invalid_turn_number(tmp_path: Path, turn_number: object):
    with pytest.raises(TypeError, match="turn_number"):
        BoardLoader().load(write_board(tmp_path, turn_number=turn_number))


def test_legacy_save_without_a_turn_number_starts_at_turn_one(tmp_path: Path):
    data = json.loads(TEST_DATA_PATH.read_text(encoding="utf-8"))
    data.pop("turn_number", None)
    path = tmp_path / "legacy-board.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    assert BoardLoader().load(str(path)).turn_number == 1


def test_a_save_with_monsters_resumes_the_current_map(tmp_path: Path):
    one_player = json.loads(TEST_DATA_PATH.read_text(encoding="utf-8"))["players"][:1]
    one_player[0]["posx"], one_player[0]["posy"] = 3, 2
    path = write_board(tmp_path, players=one_player, monsters=[{"posx": 2, "posy": 3, "hp": 1}])

    board = BoardLoader().load(path)

    assert board.current_map is not None
    assert [(m.posx, m.posy, m.hp) for m in board.current_map.monsters] == [(2, 3, 1)]
    assert [(p.posx, p.posy) for p in board.current_map.players] == [(3, 2)]


def test_a_save_without_monsters_leaves_the_map_to_create(tmp_path: Path):
    board = BoardLoader().load(write_board(tmp_path))

    assert board.current_map is None


@pytest.mark.parametrize("monsters", [{}, [{"posx": 1}], [{"posx": "1", "posy": 1, "hp": 1}]])
def test_rejects_monsters_that_are_not_valid(tmp_path: Path, monsters: object):
    with pytest.raises(TypeError):
        BoardLoader().load(write_board(tmp_path, monsters=monsters))


def test_a_board_is_loaded_from_a_json_text_without_any_file():
    board = BoardLoader().load_json(TEST_DATA_PATH.read_text(encoding="utf-8"))

    assert len(board.grids) == 2
    assert [player.name for player in board.players] == ["Barbarian", "Ranger"]


def test_a_json_text_that_is_not_a_board_is_rejected():
    with pytest.raises(TypeError):
        BoardLoader().load_json("[]")
