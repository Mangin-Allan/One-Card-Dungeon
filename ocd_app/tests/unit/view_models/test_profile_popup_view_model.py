from types import SimpleNamespace
from typing import Any

import pytest
from ocd_app.services.FakePartyService import FakePartyService
from ocd_app.services.PartyError import PartyError
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.view_models.ProfilePopupViewModel import (
    InviteMessages,
    ProfilePopupViewModel,
)


def make(players: list[str] | None = None, player: str | None = "testplayer") -> tuple[ProfilePopupViewModel, Session]:
    session = Session(player=player)
    service = FakePartyService(players or ["testplayer", "alice", "bob", "alicia"])
    return ProfilePopupViewModel(service, session), session


def failed_invite(sender: str, receiver: str) -> bool:
    return False


def test_default_state() -> None:
    view_model, _ = make()

    assert view_model.query == ""
    assert view_model.message is InviteMessages.NONE


def test_typing_text_updates_query_and_clears_message() -> None:
    view_model, _ = make()
    view_model.message = InviteMessages.PLAYER_OFFLINE

    assert view_model.type_text("ali") is True
    assert view_model.query == "ali"
    assert view_model.message is InviteMessages.NONE


def test_typing_ignores_non_printable_characters() -> None:
    view_model, _ = make()

    assert view_model.type_text("bob\n\x00\t") is True
    assert view_model.query == "bob"

    assert view_model.type_text("\n\r") is False
    assert view_model.query == "bob"


def test_query_is_limited_to_max_length() -> None:
    view_model, _ = make()
    long_pseudo = "a" * (ProfilePopupViewModel.MAX_LENGTH + 5)

    assert view_model.type_text(long_pseudo) is True
    assert len(view_model.query) == ProfilePopupViewModel.MAX_LENGTH
    assert ProfilePopupViewModel.MAX_LENGTH == 32
    assert view_model.type_text("b") is False


def test_erase_removes_last_character_and_clears_message() -> None:
    view_model, _ = make()
    assert view_model.erase() is False

    view_model.type_text("bob")
    view_model.message = InviteMessages.UNKNOW_ERROR

    assert view_model.erase() is True
    assert view_model.query == "bo"
    assert view_model.message is InviteMessages.NONE


def test_invite_empty_or_whitespace_query_sets_error_message() -> None:
    view_model, session = make()
    view_model.type_text("   ")

    assert view_model.invite() is False
    assert view_model.message is InviteMessages.ENTER_PSEUDO
    assert session.partner is None


def test_inviting_an_online_player_creates_the_party() -> None:
    view_model, session = make()
    view_model.type_text("  bob  ")

    assert view_model.invite() is True
    assert view_model.message is InviteMessages.NONE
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
    assert view_model.message is InviteMessages.PLAYER_OFFLINE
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
    assert view_model.message == expected_message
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