from unittest.mock import MagicMock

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


def test_leave_party_sends_a_request_and_waits_for_the_solo_update(monkeypatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))
    service.party = {"members": ["Alice", "Bob"]}

    assert service.leave_party()
    assert service.leave_status == "PENDING"
    assert service.bridge.sent == [{"type": "LEAVE_PARTY"}]

    service._handle_message({"type": "PARTY_UPDATED", "party": {"members": ["Alice"]}})
    assert service.leave_status == "DONE"


def test_leave_party_reports_when_lobby_connection_is_unavailable(monkeypatch) -> None:
    monkeypatch.setattr("ocd_app.services.ApiPartyService.WebSocketBridge", FakeBridge)
    service = ApiPartyService("Alice", auth=MagicMock(spec=IAuthService))
    service.party = {"members": ["Alice", "Bob"]}
    service.bridge.is_connected = False

    assert not service.leave_party()
    assert service.leave_status == "ERROR"
    assert service.last_error == "CONNECTION_LOST"
    assert service.bridge.sent == []
