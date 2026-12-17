from datetime import datetime

from ocd_app.services.GameId import new_bot_game_id, new_game_id
from ocd_app.services.SaveSummary import SaveSummary

SAVED_AT = datetime(2026, 11, 20, 14, 10).astimezone()


def test_a_coop_save_is_recognized_by_its_two_players() -> None:
    save = SaveSummary(4, "f7a219b2", SAVED_AT, ("testDorian", "testbob"))

    assert save.title == "testDorian"
    assert save.is_multiplayer


def test_a_solo_save_shows_its_player() -> None:
    save = SaveSummary(1, "game_3f9a1c2e", SAVED_AT, ("testDorian",))

    assert save.title == "testDorian"
    assert not save.is_multiplayer


def test_a_save_without_players_shows_its_name() -> None:
    assert SaveSummary(1, "game_3f9a1c2e", SAVED_AT).title == "game_3f9a1c2e"


def test_the_save_keeps_its_timestamp() -> None:
    assert SaveSummary(1, "g", SAVED_AT).saved_at == SAVED_AT


def test_a_crash_copy_is_told_from_its_save() -> None:
    save = SaveSummary(2, "g", SAVED_AT, ("testDorian",), is_crash=True, base_id=1)

    assert save.is_crash
    assert save.save_id == 1
    assert SaveSummary(1, "g", SAVED_AT, ("testDorian", "testbob")).is_multiplayer


def test_a_game_loaded_from_a_save_goes_on_in_it() -> None:
    save = SaveSummary(1, "g", SAVED_AT)

    assert (save.save_id, save.crash_id) == (1, None)


def test_a_game_loaded_from_a_crash_copy_goes_to_the_save_it_comes_from() -> None:
    assert (SaveSummary(2, "g", SAVED_AT, is_crash=True, base_id=1).save_id) == 1
    assert (SaveSummary(2, "g", SAVED_AT, is_crash=True, base_id=1).crash_id) == 2
    # The crash copy of a game never saved: saving it makes a new save.
    assert SaveSummary(3, "g", SAVED_AT, is_crash=True).save_id is None


def test_the_save_of_a_game_with_a_bot_partner_is_told_by_its_name() -> None:
    save = SaveSummary(1, new_bot_game_id(), SAVED_AT, ("testDorian",))

    assert save.with_bot
    assert not save.is_multiplayer


def test_a_solo_save_has_no_bot() -> None:
    assert not SaveSummary(1, new_game_id([]), SAVED_AT, ("testDorian",)).with_bot


def test_a_coop_save_has_no_bot_even_if_its_first_player_is_called_bot() -> None:
    save = SaveSummary(1, new_game_id(["bot", "testbob"]), SAVED_AT, ("bot", "testbob"))

    assert not save.with_bot
