from types import SimpleNamespace
from typing import Any

import pytest
from ocd_app.services.FakePartyService import FakePartyService
from ocd_app.services.PartyError import PartyError
from ocd_app.services.PartyStatus import PartyStatus
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.view_models.ProfilePopupViewModel import (
    InviteMessages,
    ProfilePopupViewModel,
    ProfileWaiting,
)


def make(players: list[str] | None = None, player: str | None = "testplayer") -> tuple[ProfilePopupViewModel, Session]:
    session = Session(player=player)
    service = FakePartyService(players or ["testplayer", "alice", "bob", "alicia"])
    return ProfilePopupViewModel(service, session), session


def failed_invite(sender: str, receiver: str) -> bool:
    return False


def test_default_state() -> None:
    view_model, _ = make()

    assert view_model.query.value == ""
    assert view_model.message.value is InviteMessages.NONE


def test_typing_text_updates_query_and_clears_message() -> None:
    view_model, _ = make()
    view_model.message.value = InviteMessages.PLAYER_OFFLINE

    assert view_model.type_text("ali") is True
    assert view_model.query.value == "ali"
    assert view_model.message.value is InviteMessages.NONE


def test_typing_ignores_non_printable_characters() -> None:
    view_model, _ = make()

    assert view_model.type_text("bob\n\x00\t") is True
    assert view_model.query.value == "bob"

    assert view_model.type_text("\n\r") is False
    assert view_model.query.value == "bob"


def test_query_is_limited_to_max_length() -> None:
    view_model, _ = make()
    long_pseudo = "a" * (ProfilePopupViewModel.MAX_LENGTH + 5)

    assert view_model.type_text(long_pseudo) is True
    assert len(view_model.query.value) == ProfilePopupViewModel.MAX_LENGTH
    assert ProfilePopupViewModel.MAX_LENGTH == 32
    assert view_model.type_text("b") is False


def test_erase_removes_last_character_and_clears_message() -> None:
    view_model, _ = make()
    assert view_model.erase() is False

    view_model.type_text("bob")
    view_model.message.value = InviteMessages.UNKNOW_ERROR

    assert view_model.erase() is True
    assert view_model.query.value == "bo"
    assert view_model.message.value is InviteMessages.NONE


def test_invite_empty_or_whitespace_query_sets_error_message() -> None:
    view_model, session = make()
    view_model.type_text("   ")

    assert view_model.invite() is False
    assert view_model.message.value is InviteMessages.ENTER_PSEUDO
    assert session.partner is None


def test_inviting_an_online_player_creates_the_party() -> None:
    view_model, session = make()
    view_model.type_text("  bob  ")

    assert view_model.invite() is True
    assert view_model.message.value is InviteMessages.NONE
    assert session.partner == "bob"


def test_inviting_an_offline_player_sets_error_message() -> None:
    fake_service: Any = SimpleNamespace(
        invite=failed_invite,
        last_error=PartyError.PLAYER_OFFLINE,
    )
    session = Session(player="testplayer")
    view_model = ProfilePopupViewModel(fake_service, session)
    view_model.type_text("unknown_player")

    assert view_model.invite() is False
    assert view_model.message.value is InviteMessages.PLAYER_OFFLINE
    assert session.partner is None


@pytest.mark.parametrize(
    ("error_code", "expected_message"),
    list(ProfilePopupViewModel.PARTY_ERROR_MESSAGE.items()),
)
def test_invite_maps_service_error_codes_to_messages(
    error_code: PartyError, expected_message: InviteMessages
) -> None:
    fake_service: Any = SimpleNamespace(
        invite=failed_invite,
        last_error=error_code,
    )
    session = Session(player="alice")
    view_model = ProfilePopupViewModel(fake_service, session)
    view_model.type_text("bob")

    assert view_model.invite() is False
    assert view_model.message.value == expected_message
    assert session.partner is None


def test_invite_uses_guest_when_session_has_no_player() -> None:
    recorded_calls: list[tuple[str, str]] = []

    def fake_invite(sender: str, receiver: str) -> bool:
        recorded_calls.append((sender, receiver))
        return True

    fake_service: Any = SimpleNamespace(invite=fake_invite)
    session = Session(player=None)
    view_model = ProfilePopupViewModel(fake_service, session)
    view_model.type_text("alice")

    assert view_model.invite() is True
    assert recorded_calls == [("GUEST", "alice")]
    assert session.partner == "alice"


def test_without_arguments_the_shared_services_are_used() -> None:
    view_model = ProfilePopupViewModel()

    assert view_model.party_service is IPartyService.instance()
    assert view_model.session is IAuthService.instance().session


# --- the answers of the lobby ----------------------------------------------------


class LobbyStub:
    """A lobby whose statuses the tests set, as the network thread does."""

    def __init__(self) -> None:
        self.invite_status: PartyStatus = PartyStatus.IDLE
        self.leave_status = "IDLE"
        self.last_error: PartyError | str = PartyError.NONE
        self.last_error_message = ""
        self.leave_accepted = True

    def invite(self, sender: str, receiver: str) -> bool:
        self.invite_status = PartyStatus.PENDING
        return True

    def leave_party(self) -> bool:
        if not self.leave_accepted:
            self.last_error_message = "NOT_IN_PARTY"
            return False
        self.leave_status = "PENDING"
        return True


def make_with_lobby(partner: str | None = None) -> tuple[ProfilePopupViewModel, LobbyStub, Session, list[str]]:
    lobby = LobbyStub()
    session = Session(player="Alice", partner=partner)
    closed: list[str] = []
    service: Any = lobby
    return ProfilePopupViewModel(service, session, on_closed=lambda: closed.append("closed")), lobby, session, closed


def test_an_invite_waits_for_the_answer_with_animated_dots() -> None:
    view_model, _, _, _ = make_with_lobby()
    view_model.type_text("bob")

    assert view_model.invite()
    assert view_model.waiting.value is ProfileWaiting.INVITE
    assert not view_model.type_text("x")  # nothing is typed while waiting

    view_model.poll(ProfilePopupViewModel.DOT_MS * 2)
    assert view_model.dots.value == 2


def test_an_accepted_invite_closes_the_popup_with_the_partner() -> None:
    view_model, lobby, session, closed = make_with_lobby()
    view_model.type_text(" bob ")
    view_model.invite()

    lobby.invite_status = PartyStatus.ACCEPTED
    view_model.poll()

    assert session.partner == "bob"
    assert view_model.closed
    assert closed == ["closed"]
    assert lobby.invite_status is PartyStatus.IDLE


def test_a_refused_invite_says_why() -> None:
    view_model, lobby, _, closed = make_with_lobby()
    view_model.type_text("bob")
    view_model.invite()

    lobby.invite_status = PartyStatus.ERROR
    lobby.last_error = PartyError.INVITE_DECLINED
    view_model.poll()

    assert view_model.message.value is InviteMessages.INVITE_DECLINED
    assert view_model.waiting.value is ProfileWaiting.NOTHING
    assert closed == []


def test_closing_while_an_invite_waits_forgets_it() -> None:
    view_model, lobby, _, closed = make_with_lobby()
    view_model.type_text("bob")
    view_model.invite()

    view_model.close()

    assert lobby.invite_status is PartyStatus.IDLE
    assert closed == ["closed"]


def test_leaving_a_group_waits_for_the_solo_party_update() -> None:
    view_model, lobby, session, closed = make_with_lobby(partner="Bob")
    assert view_model.in_party

    assert view_model.leave_party()
    assert view_model.waiting.value is ProfileWaiting.LEAVE
    view_model.close()  # not while leaving
    assert closed == []

    lobby.leave_status = "DONE"
    view_model.poll()

    assert closed == ["closed"]
    assert session.partner is None


def test_leaving_a_group_gives_up_after_a_while() -> None:
    view_model, _, session, closed = make_with_lobby(partner="Bob")
    view_model.leave_party()

    view_model.poll(ProfilePopupViewModel.LEAVE_TIMEOUT_MS)
    view_model.poll()

    assert view_model.leave_error.value == "profile_leave_connection_lost"
    assert view_model.waiting.value is ProfileWaiting.NOTHING
    assert session.partner == "Bob"
    assert closed == []


def test_a_refused_leave_request_says_why() -> None:
    view_model, lobby, _, _ = make_with_lobby(partner="Bob")
    lobby.leave_accepted = False

    assert not view_model.leave_party()

    assert view_model.leave_error.value == "profile_leave_not_in_party"
    assert lobby.leave_status == "IDLE"


def test_unsupported_server_error_explains_that_the_server_needs_an_update() -> None:
    key = ProfilePopupViewModel.leave_error_key("Type de message lobby inconnu : 'LEAVE_PARTY'")

    assert key == "profile_leave_server_update"
