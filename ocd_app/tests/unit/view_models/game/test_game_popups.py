from unittest.mock import Mock

import pytest
from fakes.FakeSaveService import FakeSaveService
from fakes.GameScenes import build_game_manager, build_player_2_game_manager
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateWin import StateWin

# --- the pause menu -----------------------------------------------------------


def test_the_pause_menu_opens_over_the_game_and_resume_closes_it() -> None:
    navigation = Mock()
    popups = GameViewModel(build_game_manager(), navigation_manager=navigation).popups

    popups.open_pause_menu()
    menu = popups.pause_menu.value
    assert menu is not None
    menu.resume()

    assert popups.pause_menu.value is None
    navigation.goto.assert_not_called()


def test_player_2_can_not_open_the_pause_menu() -> None:
    popups = GameViewModel(build_player_2_game_manager(), navigation_manager=Mock()).popups

    popups.open_pause_menu()

    assert popups.pause_menu.value is None


def test_the_pause_menu_does_not_open_over_the_end_of_the_game() -> None:
    popups = GameViewModel(build_game_manager(), Mock(), navigation_manager=Mock()).popups

    popups.open_game_over()
    popups.open_pause_menu()

    assert popups.ending
    assert popups.pause_menu.value is None


# --- the end of the game ------------------------------------------------------


def test_open_victory_shows_the_won_end_of_game() -> None:
    gm = build_game_manager()
    gm.set_state(StateWin)
    navigation = Mock()
    vm = GameViewModel(gm, Mock(), navigation_manager=navigation)

    vm.popups.open_victory()

    end = vm.popups.end_game.value
    assert end is not None
    assert (end.won, end.level, end.game_manager, end.navigation_manager) == (True, vm.context.level, gm, navigation)
    navigation.goto.assert_not_called()  # the popup opens over the game


def test_the_end_of_the_game_follows_the_server_in_a_group_of_the_screen() -> None:
    vm = GameViewModel(build_game_manager(), Mock(), navigation_manager=Mock())
    vm.popups.open_game_over()
    end = vm.popups.end_game.value
    assert end is not None and not end.won

    vm.tasks.cancel()  # the game screen goes away

    assert end.tasks.cancelled


@pytest.mark.parametrize("end", ["open_victory", "open_game_over"])
def test_the_end_of_the_game_deletes_the_crash_copy(save_service: FakeSaveService, end: str) -> None:
    popups = GameViewModel(build_game_manager(), navigation_manager=Mock()).popups

    getattr(popups, end)()

    assert save_service.crash_copies == []


def test_the_end_of_the_level_opens_in_place_of_the_pause_menu() -> None:
    gm = build_game_manager()
    popups = GameViewModel(gm, Mock(), navigation_manager=Mock()).popups
    popups.open_pause_menu()
    assert not popups.open_end_if_over()  # the game goes on

    gm.set_state(StateEndLvl)

    assert popups.open_end_if_over()
    assert popups.pause_menu.value is None
    assert popups.end_level.value is not None
    assert not popups.open_end_if_over()  # already open


# --- the rewards of the end of the level --------------------------------------


def test_the_reward_closes_its_popup_and_says_so() -> None:
    gm = build_game_manager()
    gm.set_state(StateEndLvl)
    vm = GameViewModel(gm, Mock(), navigation_manager=Mock())
    chosen = Mock()
    vm.commands.on_reward_chosen = chosen

    vm.popups.open_end_level()
    rewards = vm.popups.end_level.value
    assert rewards is not None
    rewards.choose_stat(0)

    assert vm.popups.end_level.value is None
    assert not vm.popups.ending
    chosen.assert_called_once_with()
