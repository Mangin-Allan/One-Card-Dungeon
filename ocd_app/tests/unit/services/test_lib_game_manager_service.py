from pathlib import Path

from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_lib.factory.PlayerFactory import PlayerFactory

GRID_PATH = Path(__file__).resolve().parents[4] / "ocd_lib" / "tests" / "unit" / "loader" / "grid.json"


def new_service(game_id: str = "game_3f9a1c2e") -> LibGameManagerService:
    return LibGameManagerService.new_game(str(GRID_PATH), [PlayerFactory.create_default("PlayerBase")], game_id)


def test_a_saved_game_can_be_reopened(tmp_path: Path) -> None:
    service = new_service()
    save_path = tmp_path / "game_3f9a1c2e.json"

    service.save(save_path)
    reopened = LibGameManagerService.open_save(save_path)

    assert reopened.board().players[0].name == service.board().players[0].name
    assert reopened.board().current_map_index == service.board().current_map_index


def test_a_new_game_keeps_the_id_it_was_given() -> None:
    assert new_service("game_3f9a1c2e").game_id() == "game_3f9a1c2e"


def test_a_reopened_game_takes_its_id_from_the_save_file_name(tmp_path: Path) -> None:
    save_path = tmp_path / "game_3f9a1c2e.json"
    new_service().save(save_path)

    assert LibGameManagerService.open_save(save_path).game_id() == "game_3f9a1c2e"


def test_saving_the_same_game_twice_keeps_a_single_save(tmp_path: Path) -> None:
    service = new_service()
    save_path = tmp_path / "game_3f9a1c2e.json"

    service.save(save_path)
    service.board().players[0].hp = 1
    service.save(save_path)

    assert list(tmp_path.iterdir()) == [save_path]
    assert LibGameManagerService.open_save(save_path).board().players[0].hp == 1
