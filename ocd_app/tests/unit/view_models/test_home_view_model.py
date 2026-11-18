from unittest.mock import Mock

import pytest
from ocd_app.services.IAuthService import IAuthService
from ocd_app.services.Session import Session
from ocd_app.view_models.HomeViewModel import HomeAction, HomeMenuItem, HomeViewModel
from ocd_app.views.LeaderboardView import LeaderboardView
from ocd_app.views.SettingsView import SettingsView


def test_default_state() -> None:
    view_model = HomeViewModel()

    assert view_model.hovered_button == -1
    assert not view_model.profile_hovered
    assert view_model.message == ""
    assert view_model.menu_items == tuple(HomeMenuItem)


def test_update_hover_stores_button_and_profile_state() -> None:
    view_model = HomeViewModel()

    view_model.update_hover(2, True)

    assert view_model.hovered_button == 2
    assert view_model.profile_hovered


def test_activate_profile_opens_the_profile_popup() -> None:
    view_model = HomeViewModel()

    assert view_model.activate_profile() is HomeAction.PROFILE
    assert view_model.message == ""


def test_a_guest_has_a_single_profile() -> None:
    assert HomeViewModel(session=Session()).profiles == ("GUEST",)


def test_a_logged_player_shows_his_pseudo() -> None:
    assert HomeViewModel(session=Session(player="alice")).profiles == ("alice",)


def test_a_party_shows_player_one_and_player_two() -> None:
    assert HomeViewModel(session=Session(player="alice", partner="bob")).profiles == ("alice", "bob")


@pytest.mark.parametrize(
    ("method_name", "message"),
    [
        ("load_game", "LOAD GAME - COMING SOON"),
    ],
)
def test_each_menu_action_has_a_dedicated_method(
    method_name: str, message: str
) -> None:
    view_model = HomeViewModel()

    action = getattr(view_model, method_name)()

    assert action is HomeAction.NONE
    assert view_model.message == message


def test_new_game_returns_navigation_action() -> None:
    assert HomeViewModel().new_game() is HomeAction.NEW_GAME


def test_quit_has_a_dedicated_method() -> None:
    assert HomeViewModel().quit() is HomeAction.QUIT


@pytest.mark.parametrize(
    ("index", "label"),
    [
        (1, HomeMenuItem.LOAD_GAME),
    ],
)
def test_activate_menu_button_sets_message(index: int, label: HomeMenuItem) -> None:
    view_model = HomeViewModel()

    action = view_model.activate_button(index)

    assert action is HomeAction.NONE
    assert view_model.message == f"{label.value} - COMING SOON"


def test_activate_new_game_returns_navigation_action() -> None:
    view_model = HomeViewModel()

    action = view_model.activate_button(0)

    assert action is HomeAction.NEW_GAME


def test_activate_quit_returns_quit_action() -> None:
    view_model = HomeViewModel()

    action = view_model.activate_button(4)

    assert action is HomeAction.QUIT
    assert view_model.message == ""


@pytest.mark.parametrize("index", [-1, 5, 99])
def test_activate_invalid_button_does_nothing(index: int) -> None:
    view_model = HomeViewModel()

    action = view_model.activate_button(index)

    assert action is HomeAction.NONE
    assert view_model.message == ""


def test_leaderboard_opens_the_leaderboard_screen() -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation)

    action = view_model.leaderboard()

    navigation.goto.assert_called_once_with(LeaderboardView)
    assert action is HomeAction.LEADERBOARD
    assert view_model.message == ""


def test_the_leaderboard_button_opens_the_leaderboard_screen() -> None:
    assert HomeViewModel().activate_button(2) is HomeAction.LEADERBOARD


def test_setting_opens_the_settings_screen() -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation)

    action = view_model.setting()

    navigation.goto.assert_called_once_with(SettingsView)
    assert action is HomeAction.SETTING
    assert view_model.message == ""


def test_the_setting_button_opens_the_settings_screen() -> None:
    assert HomeViewModel().activate_button(3) is HomeAction.SETTING


def test_without_session_the_one_of_the_shared_auth_service_is_used() -> None:
    assert HomeViewModel().session is IAuthService.instance().session
