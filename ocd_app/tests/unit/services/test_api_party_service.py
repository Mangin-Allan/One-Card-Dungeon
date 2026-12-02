from unittest.mock import MagicMock

from pytest import MonkeyPatch

from ocd_app.services.ApiPartyService import ApiPartyService
from ocd_app.shared.IAuthService import IAuthService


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
    assert service.last_error_message == "CONNECTION_LOST"
    assert service.bridge.sent == []


def test_leave_party_and_wait_waits_for_server_acknowledgement(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))

    assert service.leave_party_and_wait()
    assert service.leave_status == "DONE"
    assert service.bridge.sent == [{"type": "LEAVE_PARTY"}]


def test_leave_party_and_wait_reports_a_missing_acknowledgement(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))
    service.bridge.send_and_wait = MagicMock(return_value=False)

    assert not service.leave_party_and_wait()
    assert service.leave_status == "ERROR"
    assert service.last_error_message == "LEAVE_PARTY_NOT_CONFIRMED"


def test_leave_party_and_wait_reports_a_server_error(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))
    service.bridge.send_and_wait = MagicMock(
        side_effect=lambda _payload: (
            service._handle_message({"type": "ERROR", "message": "NOT_IN_PARTY"}) or True
        )
    )

    assert not service.leave_party_and_wait()
    assert service.leave_status == "ERROR"
    assert service.last_error_message == "NOT_IN_PARTY"
