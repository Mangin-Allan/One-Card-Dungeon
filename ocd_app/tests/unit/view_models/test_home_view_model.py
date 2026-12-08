from types import SimpleNamespace
from unittest.mock import Mock

import ocd_app.view_models.RemoteGameLauncher as remote_launcher_module
import pytest
from fakes.FakeLobbyService import FakeLobbyService
from ocd_app.services.FakePartyService import FakePartyService
from ocd_app.services.PartyStatus import PartyStatus
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.view_models.HomeViewModel import (
    HomeMenuItem,
    HomeMessage,
    HomeViewModel,
    PartyInvite,
)
from ocd_app.views.LeaderboardView import LeaderboardView
from ocd_app.views.LoginView import LoginView
from ocd_app.views.SettingsView import SettingsView


def test_default_state() -> None:
    view_model = HomeViewModel()

    assert view_model.message.value is HomeMessage.NONE
    assert view_model.profile_popup.value is None
    assert view_model.invite.value is None
    assert view_model.joining.value is False


def test_activate_profile_opens_the_profile_popup() -> None:
    view_model = HomeViewModel(party_service=FakePartyService())

    view_model.activate_profile()
    popup = view_model.profile_popup.value
    assert popup is not None
    assert view_model.message.value is HomeMessage.NONE

    popup.close()

    assert view_model.profile_popup.value is None


def test_nobody_logged_shows_no_profile() -> None:
    assert HomeViewModel(session=Session()).profiles.value == ()


def test_a_logged_player_shows_his_pseudo() -> None:
    assert HomeViewModel(session=Session(player="alice")).profiles.value == ("alice",)


def test_a_party_shows_player_one_and_player_two() -> None:
    view_model = HomeViewModel(session=Session(player="alice", partner="bob"), party_service=FakePartyService())

    assert view_model.profiles.value == ("alice", "bob")


def test_party_leader_is_exposed_for_the_group_profiles(lobby: FakeLobbyService) -> None:
    view_model = HomeViewModel(session=Session(player="bob", partner="testplayer"))

    assert view_model.party_leader == "testplayer"
    view_model.refresh_profiles()
    assert view_model.leader.value == "testplayer"


def test_party_leader_is_not_shown_without_a_partner() -> None:
    view_model = HomeViewModel(session=Session(player="testplayer"))

    assert view_model.party_leader is None


def test_the_menu_shows_the_administration_to_the_administrators_only() -> None:
    player = HomeViewModel(session=Session(player="alice"))
    admin = HomeViewModel(session=Session(player="admin", is_admin=True))

    assert HomeMenuItem.ADMIN_USERS not in player.menu_items
    assert admin.menu_items.index(HomeMenuItem.ADMIN_USERS) == 3


def test_new_game_opens_the_new_game_screen() -> None:
    navigation = Mock()

    HomeViewModel(navigation, Session()).activate(HomeMenuItem.NEW_GAME)

    navigation.goto.assert_called_once()


def test_quit_asks_the_view_to_close_the_game() -> None:
    on_quit = Mock()
    view_model = HomeViewModel(on_quit=on_quit)

    view_model.activate(HomeMenuItem.QUIT)

    on_quit.assert_called_once_with()
    assert view_model.message.value is HomeMessage.NONE


def test_quit_without_handler_does_nothing() -> None:
    HomeViewModel().quit()


def test_leaderboard_opens_the_leaderboard_screen() -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation)

    view_model.activate(HomeMenuItem.LEADERBOARD)

    navigation.goto.assert_called_once_with(LeaderboardView)
    assert view_model.message.value is HomeMessage.NONE


def test_setting_opens_the_settings_screen() -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation)

    view_model.activate(HomeMenuItem.SETTINGS)

    navigation.goto.assert_called_once_with(SettingsView)
    assert view_model.message.value is HomeMessage.NONE


def test_admin_menu_item_opens_user_management() -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation, Session(player="admin", is_admin=True))

    view_model.activate(HomeMenuItem.ADMIN_USERS)

    from ocd_app.views.AdminUsersView import AdminUsersView

    navigation.goto.assert_called_once_with(AdminUsersView)


def test_non_admin_cannot_open_user_management() -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation, Session(player="alice"))

    view_model.admin_users()

    navigation.goto.assert_not_called()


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
    assert view_model.message.value is HomeMessage.PARTY_LEADER_LOAD_ONLY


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


# --- the lobby, read at each frame -----------------------------------------------


def test_the_partner_who_joined_the_party_is_shown(lobby: FakeLobbyService) -> None:
    session = Session(player="testplayer")
    view_model = HomeViewModel(Mock(), session)
    profiles: list[tuple[str, ...]] = []
    view_model.profiles.subscribe(profiles.append)

    view_model.poll(16)
    view_model.poll(16)  # nothing changed: nothing is told

    assert session.partner == "bob"
    assert profiles == [("testplayer", "bob")]
    assert view_model.leader.value == "testplayer"


def test_an_invite_received_opens_its_popup_and_is_answered(lobby: FakeLobbyService) -> None:
    lobby.party = {}
    lobby.pending_invites.append({"invite_id": "i1", "from": "alice"})
    lobby.accept_invite = Mock()  # type: ignore[method-assign]
    view_model = HomeViewModel(Mock(), Session(player="testplayer"))

    view_model.poll(16)
    assert view_model.invite.value == PartyInvite("i1", "alice")

    view_model.accept_invite()

    lobby.accept_invite.assert_called_once_with("i1")
    assert view_model.invite.value is None
    assert view_model.joining.value is True  # no bridge: joined at the next frame
    view_model.poll(16)
    assert view_model.joining.value is False


def test_a_declined_invite_closes_its_popup(lobby: FakeLobbyService) -> None:
    lobby.party = {}
    lobby.pending_invites.append({"invite_id": "i1", "from": "alice"})
    lobby.decline_invite = Mock()  # type: ignore[method-assign]
    view_model = HomeViewModel(Mock(), Session(player="testplayer"))
    view_model.poll(16)

    view_model.decline_invite()

    lobby.decline_invite.assert_called_once_with("i1")
    assert view_model.invite.value is None
    assert view_model.joining.value is False


def test_an_invite_waits_while_the_profile_popup_is_open(lobby: FakeLobbyService) -> None:
    lobby.party = {}
    view_model = HomeViewModel(Mock(), Session(player="testplayer"))
    view_model.activate_profile()
    lobby.pending_invites.append({"invite_id": "i1", "from": "alice"})

    view_model.poll(16)

    assert view_model.invite.value is None
    assert lobby.pending_invites


def test_the_profile_popup_closes_when_the_invite_is_accepted(lobby: FakeLobbyService) -> None:
    lobby.party = {}
    view_model = HomeViewModel(Mock(), Session(player="testplayer"))
    view_model.activate_profile()
    popup = view_model.profile_popup.value
    assert popup is not None
    popup.type_text("bob")
    lobby.invite_status = PartyStatus.ACCEPTED
    lobby.party = {"leader": "testplayer", "members": ["testplayer", "bob"]}

    view_model.poll(16)

    assert view_model.profile_popup.value is None
    assert view_model.profiles.value == ("testplayer", "bob")


def test_the_guest_goes_to_the_new_game_screen_opened_by_the_leader(lobby: FakeLobbyService) -> None:
    lobby.party.update(leader="bob", in_setup=True, launch_mode="newGame")
    navigation = Mock()
    view_model = HomeViewModel(navigation, Session(player="testplayer"))

    view_model.poll(16)

    navigation.goto.assert_called_once()


def test_nothing_is_read_while_nobody_is_logged_in() -> None:
    service = Mock()
    view_model = HomeViewModel(Mock(), Session(), party_service=service)

    view_model.poll(16)

    assert service.mock_calls == []


def test_logout_dissolves_party_and_returns_to_login_even_when_request_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    auth = Mock(spec=IAuthService)
    auth.session = Session(player="Alice", partner="Bob")
    party_service = Mock(spec=IPartyService)
    party_service.leave_party_and_wait.return_value = False
    reset_party = Mock()
    monkeypatch.setattr(IAuthService, "instance", Mock(return_value=auth))
    monkeypatch.setattr(IPartyService, "reset", reset_party)
    navigation = Mock()
    view_model = HomeViewModel(navigation, auth.session, party_service=party_service)

    view_model.logout()

    party_service.leave_party_and_wait.assert_called_once_with()
    auth.logout.assert_called_once_with()
    reset_party.assert_called_once_with()
    navigation.goto.assert_called_once_with(LoginView)


def test_logout_alone_does_not_ask_to_leave_a_party(monkeypatch: pytest.MonkeyPatch) -> None:
    auth = SimpleNamespace(session=Session(player="Alice"), logout=Mock())
    party_service = Mock(spec=IPartyService)
    monkeypatch.setattr(IAuthService, "instance", Mock(return_value=auth))
    monkeypatch.setattr(IPartyService, "reset", Mock())

    HomeViewModel(Mock(), auth.session, party_service=party_service).logout()  # type: ignore[arg-type]

    party_service.leave_party_and_wait.assert_not_called()
    auth.logout.assert_called_once_with()
