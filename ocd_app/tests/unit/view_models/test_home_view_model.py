from collections.abc import Callable
from types import SimpleNamespace
from unittest.mock import Mock

import ocd_app.view_models.RemoteGameLauncher as remote_launcher_module
import pytest
from fakes.FakeLobbyService import FakeLobbyService
from ocd_app.services.FakePartyService import FakePartyService
from ocd_app.services.PartyInvite import PartyInvite
from ocd_app.services.PartyStatus import PartyStatus
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.shared.Tasks import Tasks
from ocd_app.view_models.HomeViewModel import (
    HomeMenuItem,
    HomeMessage,
    HomeViewModel,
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
    service = FakePartyService()
    service.party = {"leader": "alice", "members": ["alice", "bob"]}
    view_model = HomeViewModel(session=Session(player="alice"), party_service=service)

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
    lobby.game_ready_event = event  # the game server opened the game: joined at once

    launcher.open_saved_game.assert_called_once_with(navigation, event)
    assert lobby.game_ready_event is None


def test_a_new_game_ready_is_left_to_the_new_game_screen(lobby: FakeLobbyService, launcher: Mock) -> None:
    view_model = HomeViewModel(Mock(), Session(player="bob", partner="testplayer"))
    lobby.game_ready_event = {"room_id": "r2", "player_index": 1, "save_data": None}

    assert view_model.join_loaded_game() is False
    assert lobby.game_ready_event is not None


# --- the lobby, followed while the menu is open ------------------------------------


def test_the_partner_who_joined_the_party_is_shown(lobby: FakeLobbyService) -> None:
    lobby.party = {}
    session = Session(player="testplayer")
    view_model = HomeViewModel(Mock(), session)
    profiles: list[tuple[str, ...]] = []
    view_model.profiles.subscribe(profiles.append)

    lobby.party = {"leader": "testplayer", "members": ["testplayer", "bob"]}
    lobby.party = {"leader": "testplayer", "members": ["testplayer", "bob"]}  # the same: nothing is told

    assert session.partner == "bob"
    assert profiles == [("testplayer", "bob")]
    assert view_model.leader.value == "testplayer"


def test_the_party_known_before_the_menu_is_shown_at_once(lobby: FakeLobbyService) -> None:
    session = Session(player="testplayer")

    view_model = HomeViewModel(Mock(), session)

    assert view_model.profiles.value == ("testplayer", "bob")


def test_an_invite_received_opens_its_popup_and_is_answered(lobby: FakeLobbyService) -> None:
    lobby.party = {}
    view_model = HomeViewModel(Mock(), Session(player="testplayer"))

    lobby.receive_invite(PartyInvite("i1", "alice"))
    assert view_model.invite.value == PartyInvite("i1", "alice")
    popup = view_model.invite_popup.value
    assert popup is not None and popup.invite == PartyInvite("i1", "alice")

    popup.accept()

    assert lobby.invites.value == ()
    assert view_model.invite.value is None
    assert view_model.joining.value is False  # the lobby is reachable


def test_accepting_while_the_lobby_is_unreachable_waits_for_it(lobby: FakeLobbyService) -> None:
    lobby.party = {}
    lobby.connected.value = False
    view_model = HomeViewModel(Mock(), Session(player="testplayer"))
    lobby.receive_invite(PartyInvite("i1", "alice"))
    popup = view_model.invite_popup.value
    assert popup is not None

    popup.accept()
    assert view_model.joining.value is True

    lobby.connected.value = True
    assert view_model.joining.value is False


def test_a_declined_invite_closes_its_popup(lobby: FakeLobbyService) -> None:
    lobby.party = {}
    lobby.receive_invite(PartyInvite("i1", "alice"))  # received before the menu opened
    view_model = HomeViewModel(Mock(), Session(player="testplayer"))
    popup = view_model.invite_popup.value
    assert popup is not None and popup.invite == PartyInvite("i1", "alice")

    popup.decline()

    assert lobby.invites.value == ()
    assert view_model.invite.value is None
    assert view_model.joining.value is False


def test_an_invite_waits_while_the_profile_popup_is_open(lobby: FakeLobbyService) -> None:
    lobby.party = {}
    view_model = HomeViewModel(Mock(), Session(player="testplayer"))
    view_model.activate_profile()
    popup = view_model.profile_popup.value
    assert popup is not None

    lobby.receive_invite(PartyInvite("i1", "alice"))
    assert view_model.invite_popup.value is None

    popup.close()
    invite_popup = view_model.invite_popup.value
    assert invite_popup is not None and invite_popup.invite == PartyInvite("i1", "alice")


def test_the_profile_popup_closes_when_the_invite_is_accepted(lobby: FakeLobbyService) -> None:
    lobby.party = {}
    view_model = HomeViewModel(Mock(), Session(player="testplayer"))
    view_model.activate_profile()
    popup = view_model.profile_popup.value
    assert popup is not None
    popup.type_text("bob")
    assert popup.invite()

    lobby.party = {"leader": "testplayer", "members": ["testplayer", "bob"]}
    lobby.invite_status = PartyStatus.ACCEPTED

    assert view_model.profile_popup.value is None
    assert view_model.profiles.value == ("testplayer", "bob")


def test_the_guest_goes_to_the_new_game_screen_opened_by_the_leader(lobby: FakeLobbyService) -> None:
    navigation = Mock()
    HomeViewModel(navigation, Session(player="testplayer"))

    lobby.party = {**lobby.party, "leader": "bob", "in_setup": True, "launch_mode": "newGame"}

    navigation.goto.assert_called_once()


def test_a_setup_opened_while_the_guest_was_away_is_joined_once_the_menu_is_shown(
    lobby: FakeLobbyService,
) -> None:
    lobby.party.update(leader="bob", in_setup=True, launch_mode="newGame")
    navigation = Mock()
    HomeViewModel(navigation, Session(player="testplayer"))
    navigation.goto.assert_not_called()  # not while the menu is being built

    MainThreadExecutor.run_pending()  # its first frame

    navigation.goto.assert_called_once()


def test_a_menu_that_left_no_longer_follows_the_lobby(lobby: FakeLobbyService) -> None:
    navigation = Mock()
    view_model = HomeViewModel(navigation, Session(player="testplayer"))

    view_model.tasks.cancel()  # the screen is replaced (ComposedView.dispose)
    lobby.party = {**lobby.party, "leader": "bob", "in_setup": True, "launch_mode": "newGame"}

    navigation.goto.assert_not_called()
    assert lobby.party_state.subscriber_count == 0


def test_nothing_is_read_while_nobody_is_logged_in() -> None:
    service = Mock()
    HomeViewModel(Mock(), Session(), party_service=service)

    MainThreadExecutor.run_pending()

    assert service.mock_calls == []


@pytest.fixture
def jobs(monkeypatch: pytest.MonkeyPatch) -> list[Callable[[], None]]:
    """The requests started in the background, run when the test decides."""
    started: list[Callable[[], None]] = []
    monkeypatch.setattr(Tasks, "start_thread", staticmethod(started.append))
    return started


def test_logout_dissolves_party_and_returns_to_login_even_when_request_fails(
    monkeypatch: pytest.MonkeyPatch, jobs: list[Callable[[], None]]
) -> None:
    auth = Mock(spec=IAuthService)
    auth.session = Session(player="Alice")
    party_service = FakeLobbyService("Alice", "Bob")
    party_service.leave_party_and_wait = Mock(return_value=False)  # type: ignore[method-assign]
    reset_party = Mock()
    monkeypatch.setattr(IAuthService, "instance", Mock(return_value=auth))
    monkeypatch.setattr(IPartyService, "reset", reset_party)
    navigation = Mock()
    view_model = HomeViewModel(navigation, auth.session, party_service=party_service)

    view_model.logout()
    assert view_model.leaving.value  # the loading veil, while the server is asked
    view_model.logout()  # once
    auth.logout.assert_not_called()

    jobs[0]()  # the server did not answer in time
    MainThreadExecutor.run_pending()

    party_service.leave_party_and_wait.assert_called_once_with()
    auth.logout.assert_called_once_with()
    reset_party.assert_called_once_with()
    navigation.goto.assert_called_once_with(LoginView)
    assert not view_model.leaving.value


def test_logout_alone_does_not_ask_to_leave_a_party(
    monkeypatch: pytest.MonkeyPatch, jobs: list[Callable[[], None]]
) -> None:
    auth = SimpleNamespace(session=Session(player="Alice"), logout=Mock())
    party_service = FakePartyService()
    monkeypatch.setattr(IAuthService, "instance", Mock(return_value=auth))
    monkeypatch.setattr(IPartyService, "reset", Mock())

    HomeViewModel(Mock(), auth.session, party_service=party_service).logout()  # type: ignore[arg-type]

    assert jobs == []  # nothing to leave: logged out at once
    auth.logout.assert_called_once_with()
