from pathlib import Path

from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_lib.factory.PlayerFactory import PlayerFactory

GRID_PATH = Path(__file__).resolve().parents[4] / "ocd_lib" / "tests" / "unit" / "loader" / "grid.json"


def new_service(game_id: str = "game_3f9a1c2e") -> LibGameManagerService:
    return LibGameManagerService.new_game(str(GRID_PATH), [PlayerFactory.create_default("PlayerBase")], game_id)


def test_a_saved_game_can_be_reopened() -> None:
    service = new_service()

    reopened = LibGameManagerService.from_save(service.serialise(), "game_3f9a1c2e", 7)

    assert reopened.board().players[0].name == service.board().players[0].name
    assert reopened.board().current_map_index == service.board().current_map_index


def test_a_new_game_keeps_the_id_it_was_given_and_is_not_saved_yet() -> None:
    service = new_service("game_3f9a1c2e")

    assert service.game_id() == "game_3f9a1c2e"
    assert service.save_id is None


def test_a_reopened_game_keeps_its_id_and_its_save() -> None:
    reopened = LibGameManagerService.from_save(new_service().serialise(), "game_3f9a1c2e", 7)

    assert reopened.game_id() == "game_3f9a1c2e"
    assert reopened.save_id == 7


def test_the_json_follows_the_game() -> None:
    service = new_service()
    service.board().players[0].hp = 1
    service.board().set_turn_number(6)

    reopened = LibGameManagerService.from_save(service.serialise(), "g", 1)

    assert reopened.board().players[0].hp == 1
    assert reopened.board().turn_number == 6
