from unittest.mock import Mock

import ocd_app.view_models.RemoteGameLauncher as remote_launcher_module
import pytest
from fakes.FakeLobbyService import FakeLobbyService
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.view_models.HomeViewModel import HomeAction, HomeMessage, HomeViewModel
from ocd_app.views.LeaderboardView import LeaderboardView
from ocd_app.views.SettingsView import SettingsView


def test_default_state() -> None:
    view_model = HomeViewModel()

    assert view_model.hovered_button == -1
    assert not view_model.profile_hovered
    assert view_model.message is HomeMessage.NONE


def test_update_hover_stores_button_and_profile_state() -> None:
    view_model = HomeViewModel()

    view_model.update_hover(2, True)

    assert view_model.hovered_button == 2
    assert view_model.profile_hovered


def test_activate_profile_opens_the_profile_popup() -> None:
    view_model = HomeViewModel()

    assert view_model.activate_profile() is HomeAction.PROFILE
    assert view_model.message is HomeMessage.NONE


def test_nobody_logged_shows_no_profile() -> None:
    assert HomeViewModel(session=Session()).profiles == ()


def test_a_logged_player_shows_his_pseudo() -> None:
    assert HomeViewModel(session=Session(player="alice")).profiles == ("alice",)


def test_a_party_shows_player_one_and_player_two() -> None:
    assert HomeViewModel(session=Session(player="alice", partner="bob")).profiles == ("alice", "bob")


def test_party_leader_is_exposed_for_the_group_profiles(lobby: FakeLobbyService) -> None:
    view_model = HomeViewModel(session=Session(player="bob", partner="testplayer"))

    assert view_model.party_leader == "testplayer"


def test_party_leader_is_not_shown_without_a_partner() -> None:
    view_model = HomeViewModel(session=Session(player="testplayer"))

    assert view_model.party_leader is None


def test_new_game_returns_navigation_action() -> None:
    assert HomeViewModel().new_game() is HomeAction.NEW_GAME


def test_quit_has_a_dedicated_method() -> None:
    assert HomeViewModel().quit() is HomeAction.QUIT

def test_activate_new_game_returns_navigation_action() -> None:
    view_model = HomeViewModel()

    action = view_model.activate_button(0)

    assert action is HomeAction.NEW_GAME


def test_activate_quit_returns_quit_action() -> None:
    view_model = HomeViewModel()

    action = view_model.activate_button(4)

    assert action is HomeAction.QUIT
    assert view_model.message is HomeMessage.NONE


@pytest.mark.parametrize("index", [-1, 5, 99])
def test_activate_invalid_button_does_nothing(index: int) -> None:
    view_model = HomeViewModel()

    action = view_model.activate_button(index)

    assert action is HomeAction.NONE
    assert view_model.message is HomeMessage.NONE


def test_leaderboard_opens_the_leaderboard_screen() -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation)

    action = view_model.leaderboard()

    navigation.goto.assert_called_once_with(LeaderboardView)
    assert action is HomeAction.LEADERBOARD
    assert view_model.message is HomeMessage.NONE


def test_the_leaderboard_button_opens_the_leaderboard_screen() -> None:
    assert HomeViewModel().activate_button(2) is HomeAction.LEADERBOARD


def test_setting_opens_the_settings_screen() -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation)

    action = view_model.setting()

    navigation.goto.assert_called_once_with(SettingsView)
    assert action is HomeAction.SETTING
    assert view_model.message is HomeMessage.NONE


def test_the_setting_button_opens_the_settings_screen() -> None:
    assert HomeViewModel().activate_button(3) is HomeAction.SETTING


def test_admin_menu_button_opens_user_management() -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation, Session(player="admin", is_admin=True))

    assert view_model.activate_button(3) is HomeAction.ADMIN_USERS

    from ocd_app.views.AdminUsersView import AdminUsersView

    navigation.goto.assert_called_once_with(AdminUsersView)


def test_non_admin_cannot_open_user_management() -> None:
    view_model = HomeViewModel(session=Session(player="alice"))

    assert view_model.admin_users() is HomeAction.NONE
    assert view_model.activate_button(3) is HomeAction.SETTING


def test_without_session_the_one_of_the_shared_auth_service_is_used() -> None:
    assert HomeViewModel().session is IAuthService.instance().session


# --- loading a game with the party -----------------------------------------------


@pytest.fixture
def lobby(monkeypatch: pytest.MonkeyPatch) -> FakeLobbyService:
    """testplayer leads a party with bob."""
    service = FakeLobbyService("testplayer", "bob")
    monkeypatch.setattr(IPartyService, "_instance", service)
    return service


@pytest.fixture
def launcher(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Joins the game of the game server, replaced so no server is needed."""
    launcher = Mock()
    launcher.open_saved_game.return_value = True
    monkeypatch.setattr(remote_launcher_module, "RemoteGameLauncher", launcher)
    return launcher


def test_the_leader_opens_load_game_without_moving_the_guest(lobby: FakeLobbyService) -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation, Session(player="testplayer", partner="bob"))

    view_model.load_game()

    navigation.goto.assert_called_once()
    assert lobby.launch_modes == []


def test_the_guest_can_not_open_load_game(lobby: FakeLobbyService) -> None:
    lobby.party["leader"] = "bob"
    navigation = Mock()
    view_model = HomeViewModel(navigation, Session(player="testplayer", partner="bob"))

    view_model.load_game()

    navigation.goto.assert_not_called()
    assert view_model.message is HomeMessage.PARTY_LEADER_LOAD_ONLY


def test_the_guest_joins_the_game_loaded_by_the_leader(lobby: FakeLobbyService, launcher: Mock) -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation, Session(player="bob", partner="testplayer"))
    assert view_model.join_loaded_game() is False

    event = {"room_id": "r2", "player_index": 1, "save_data": {"level": 0}}
    lobby.game_ready_event = event

    assert view_model.join_loaded_game() is True
    launcher.open_saved_game.assert_called_once_with(navigation, event)
    assert lobby.game_ready_event is None


def test_a_new_game_ready_is_left_to_the_new_game_screen(lobby: FakeLobbyService, launcher: Mock) -> None:
    view_model = HomeViewModel(Mock(), Session(player="bob", partner="testplayer"))
    lobby.game_ready_event = {"room_id": "r2", "player_index": 1, "save_data": None}

    assert view_model.join_loaded_game() is False
    assert lobby.game_ready_event is not None
