"""The access token sent to the game server: the current one, renewed when the server refuses it."""

from unittest.mock import MagicMock

import httpx
import ocd_app.services.ApiPartyService as party_module
import pytest
from ocd_app.services.ApiPartyService import ApiPartyService
from ocd_app.services.FakeAuthService import FakeAuthService
from ocd_app.services.Session import Session
from ocd_app.services.WebSocketBridge import WebSocketBridge
from ocd_app.shared.IPartyService import IPartyService
from socketio.exceptions import ConnectionError as SioConnectionError


class RenewingAuth(FakeAuthService):
    """A session whose access token expires: refresh gives the next one, as the API does."""

    def __init__(self, refresh_works: bool = True) -> None:
        super().__init__()
        self.session = Session(player="alice", token="access-1", refresh_token="refresh")
        self.refresh_works = refresh_works
        self.refused: list[str | None] = []

    def refresh(self, failed_token: str | None = None) -> bool:
        self.refused.append(failed_token)
        if not self.refresh_works:
            self.expire()
            return False
        self.session.token = f"access-{len(self.refused) + 1}"
        return True


def make_bridge(auth: RenewingAuth) -> WebSocketBridge:
    bridge = WebSocketBridge("ws://game", {"channel": "lobby", "pseudo": "alice"}, auth_service=auth)
    bridge.sio = MagicMock()
    return bridge


# --- WebSocketBridge ---------------------------------------------------------


def test_each_connection_sends_the_current_token() -> None:
    auth = RenewingAuth()
    bridge = make_bridge(auth)

    assert bridge._connection_auth() == {"channel": "lobby", "pseudo": "alice", "token": "access-1"}
    auth.session.token = "access-9"  # renewed meanwhile by a request to the API
    assert bridge._connection_auth()["token"] == "access-9"


def test_a_connection_refused_by_the_server_renews_the_token() -> None:
    auth = RenewingAuth()
    bridge = make_bridge(auth)
    bridge._connection_auth()

    bridge._handle_connect_error({"message": "Connection refused by server"})

    assert auth.refused == ["access-1"]
    assert bridge._connection_auth()["token"] == "access-2"


def test_a_network_error_does_not_renew_the_token() -> None:
    auth = RenewingAuth()
    bridge = make_bridge(auth)

    bridge._handle_connect_error("Connection error")

    assert auth.refused == []


def test_a_first_connection_refused_is_tried_again_with_the_renewed_token() -> None:
    auth = RenewingAuth()
    bridge = make_bridge(auth)
    sent: list[str] = []

    def connect(*_args: object, auth: object, **_kwargs: object) -> None:
        assert callable(auth)
        data = auth()
        sent.append(data["token"])
        if data["token"] == "access-1":
            bridge._handle_connect_error({"message": "Connection refused by server"})
            raise SioConnectionError("refused")

    bridge.sio.connect.side_effect = connect

    bridge._run()

    assert sent == ["access-1", "access-2"]
    bridge.sio.wait.assert_called_once_with()


def test_a_connection_refused_again_is_given_up() -> None:
    auth = RenewingAuth(refresh_works=False)
    bridge = make_bridge(auth)

    def connect(*_args: object, auth: object, **_kwargs: object) -> None:
        assert callable(auth)
        auth()
        bridge._handle_connect_error({"message": "Connection refused by server"})
        raise SioConnectionError("refused")

    bridge.sio.connect.side_effect = connect

    bridge._run()

    assert bridge.sio.connect.call_count == 1
    assert auth.session.expired is True
    bridge.sio.wait.assert_not_called()


# --- ApiPartyService ---------------------------------------------------------


@pytest.fixture
def party(monkeypatch: pytest.MonkeyPatch) -> tuple[ApiPartyService, RenewingAuth, list[str | None]]:
    """The lobby of alice, without a game server: the requests to start a game are recorded."""
    monkeypatch.setattr(party_module, "WebSocketBridge", MagicMock())
    auth = RenewingAuth()
    service = ApiPartyService("alice", auth=auth)
    service.party = {"party_id": "p1"}
    sent: list[str | None] = []
    accepted = {"access-2"}

    def post_room(_client: httpx.Client, token: str | None) -> httpx.Response:
        sent.append(token)
        request = httpx.Request("POST", "http://game/api/rooms/")
        if token in accepted:
            return httpx.Response(201, json={"room_id": "r1"}, request=request)
        return httpx.Response(401, json={"detail": "Token invalide ou expiré."}, request=request)

    monkeypatch.setattr(service, "_post_room", post_room)
    return service, auth, sent


def test_starting_a_game_with_an_expired_token_renews_it_and_starts_it(
    party: tuple[ApiPartyService, RenewingAuth, list[str | None]],
) -> None:
    service, auth, sent = party

    assert service.launch_game() == {"room_id": "r1"}

    assert sent == ["access-1", "access-2"]
    assert auth.refused == ["access-1"]


def test_starting_a_game_when_the_session_can_not_be_renewed_ends_it(
    party: tuple[ApiPartyService, RenewingAuth, list[str | None]],
) -> None:
    service, auth, sent = party
    auth.refresh_works = False

    with pytest.raises(httpx.HTTPStatusError):
        service.launch_game()

    assert sent == ["access-1"]
    assert auth.session.expired is True


# --- IPartyService.reset -------------------------------------------------------


def test_the_lobby_is_left_when_the_session_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    lobby = MagicMock()
    monkeypatch.setattr(IPartyService, "_instance", lobby)

    IPartyService.reset()

    lobby.close.assert_called_once_with()
    assert IPartyService._instance is None
    IPartyService.reset()  # nothing left to close
