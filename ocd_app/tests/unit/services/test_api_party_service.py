from unittest.mock import MagicMock

from ocd_app.services.ApiPartyService import ApiPartyService
from ocd_app.services.LeaveError import LeaveError
from ocd_app.services.PartyInvite import PartyInvite
from ocd_app.services.PartyStatus import PartyStatus
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from pytest import MonkeyPatch


class FakeBridge:
    def __init__(self, **kwargs: object) -> None:
        self.is_connected = True
        self.sent: list[dict[str, object]] = []

    def start(self) -> None:
        pass

    def send(self, payload: dict[str, object]) -> None:
        self.sent.append(payload)

    def send_and_wait(self, payload: dict[str, object], timeout: float = 2.0) -> bool:
        self.sent.append(payload)
        return True


def test_leave_party_sends_a_request_and_waits_for_the_solo_update(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))
    service.party = {"members": ["Alice", "Bob"]}

    assert service.leave_party()
    assert service.leave_status == "PENDING"
    assert service.bridge.sent == [{"type": "LEAVE_PARTY"}]

    service._handle_message({"type": "PARTY_UPDATED", "party": {"members": ["Alice"]}})
    assert service.leave_status == "DONE"


def test_leave_party_reports_when_lobby_connection_is_unavailable(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))
    service.party = {"members": ["Alice", "Bob"]}
    service.bridge.is_connected = False

    assert not service.leave_party()
    assert service.leave_status == "ERROR"
    assert service.last_leave_error is LeaveError.CONNECTION_LOST
    assert service.bridge.sent == []


def test_a_server_that_does_not_know_leave_party_needs_an_update(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))
    service.party = {"members": ["Alice", "Bob"]}
    service.leave_party()

    service._handle_message({"type": "ERROR", "message": "Type de message lobby inconnu : 'LEAVE_PARTY'"})

    assert service.leave_status == "ERROR"
    assert service.last_leave_error is LeaveError.SERVER_NEEDS_UPDATE


def test_a_refused_leave_request_gives_the_code_of_the_lobby(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))
    service.party = {"members": ["Alice", "Bob"]}
    service.leave_party()

    service._handle_message({"type": "ERROR", "message": "NOT_IN_PARTY"})

    assert service.last_leave_error is LeaveError.NOT_IN_PARTY


def test_leave_party_and_wait_waits_for_server_acknowledgement(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))

    assert service.leave_party_and_wait()
    assert service.bridge.sent == [{"type": "LEAVE_PARTY"}]
    assert service.leave_status == "IDLE"  # it runs in a thread: the state is left to the lobby message


def test_leave_party_and_wait_reports_a_missing_acknowledgement(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))
    service.bridge.send_and_wait = MagicMock(return_value=False)

    assert not service.leave_party_and_wait()
    assert service.leave_status == "IDLE"


# --- the messages of the lobby -------------------------------------------------------------


def test_a_message_of_the_websocket_thread_is_applied_by_the_game_loop(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))
    seen: list[dict[str, object]] = []
    service.party_state.subscribe(seen.append)

    service._receive({"type": "PARTY_UPDATED", "party": {"members": ["Alice", "Bob"]}})
    assert seen == []  # the thread of the WebSocket does not touch the state

    MainThreadExecutor.run_pending()
    assert seen == [{"members": ["Alice", "Bob"]}]
    assert service.invite_status is PartyStatus.ACCEPTED


def test_an_invite_received_waits_until_it_is_answered(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))

    service._handle_message({"type": "PARTY_INVITE", "invite_id": "i1", "from": "Bob"})
    service._handle_message({"type": "PARTY_INVITE", "invite_id": "i2", "from": "Carol"})
    assert service.invites.value == (PartyInvite("i1", "Bob"), PartyInvite("i2", "Carol"))

    service.accept_invite("i1")
    service.decline_invite("i2")

    assert service.invites.value == ()
    assert service.bridge.sent == [
        {"type": "ACCEPT_INVITE", "invite_id": "i1"},
        {"type": "DECLINE_INVITE", "invite_id": "i2"},
    ]


def test_the_connection_is_followed_on_the_game_loop(monkeypatch: MonkeyPatch) -> None:
    bridges: list[dict[str, object]] = []

    def make_bridge(**kwargs: object) -> FakeBridge:
        bridges.append(kwargs)
        return FakeBridge(**kwargs)

    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", make_bridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))
    assert service.connected.value is False

    on_connect = bridges[0]["on_connect"]
    assert callable(on_connect)
    on_connect()  # in the thread of the WebSocket
    assert service.connected.value is False
    MainThreadExecutor.run_pending()

    assert service.connected.value is True
