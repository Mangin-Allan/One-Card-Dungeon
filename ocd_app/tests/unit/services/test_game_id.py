import re

from ocd_app.services.GameId import new_game_id


def test_a_solo_game_without_pseudo_is_named_game_and_its_id() -> None:
    assert new_game_id([], token="3f9a1c2e") == "game_3f9a1c2e"


def test_a_multiplayer_game_puts_the_pseudos_between_game_and_its_id() -> None:
    assert new_game_id(["Alice", "Bob"], token="3f9a1c2e") == "game_Alice_Bob_3f9a1c2e"


def test_each_new_game_gets_its_own_short_guid() -> None:
    first, second = new_game_id([]), new_game_id([])

    assert re.fullmatch(r"game_[0-9a-f]{8}", first)
    assert first != second
