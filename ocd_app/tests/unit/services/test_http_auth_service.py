import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, ClassVar

import pytest
from ocd_app.services.ApiClient import ApiClient
from ocd_app.services.AuthResult import AuthResult
from ocd_app.services.HttpAuthService import HttpAuthService


class FakeApiHandler(BaseHTTPRequestHandler):
    """A tiny API: accounts in memory, "_" refused in the pseudos, refresh tokens used once, like the real one."""

    accounts: ClassVar[dict[str, str]] = {}
    admins: ClassVar[set[str]] = set()
    refresh_tokens: ClassVar[set[str]] = set()
    given: ClassVar[int] = 0
    logouts: ClassVar[list[str]] = []

    @classmethod
    def _tokens(cls, pseudo: str) -> dict[str, Any]:
        cls.given += 1
        refresh = f"refresh-{pseudo}-{cls.given}"
        cls.refresh_tokens.add(refresh)
        return {
            "access_token": f"access-{pseudo}-{cls.given}",
            "refresh_token": refresh,
            "expires_in": 900,
            "is_admin": pseudo in cls.admins,
        }

    def do_POST(self) -> None:
        length = int(self.headers["Content-Length"])
        body: dict[str, str] = json.loads(self.rfile.read(length))
        if self.path == "/auth/refresh":
            if body["refresh_token"] in self.refresh_tokens:
                self.refresh_tokens.remove(body["refresh_token"])
                self._answer(200, self._tokens("alice"))
            else:
                self._answer(401, {"detail": "Session expired"})
            return
        if self.path == "/auth/logout":
            self.logouts.append(body["refresh_token"])
            self.refresh_tokens.discard(body["refresh_token"])
            self._answer(204, {})
            return
        pseudo, password = body["username"], body["password"]
        if self.path == "/auth/register":
            if "_" in pseudo:
                self._answer(422, {"detail": "invalid"})
            elif pseudo in self.accounts:
                self._answer(409, {"detail": "taken"})
            else:
                self.accounts[pseudo] = password
                self._answer(201, {"id": len(self.accounts), "username": pseudo})
        elif self.path == "/auth/token":
            if self.accounts.get(pseudo) == password:
                self._answer(200, self._tokens(pseudo))
            else:
                self._answer(401, {"detail": "wrong"})
        else:
            self._answer(404, {})

    def _answer(self, status: int, body: dict[str, Any]) -> None:
        data = b"" if status == 204 else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep the test output quiet."""


@pytest.fixture
def api_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    # A proxy that doesn't exist: a local API must be called without it.
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    FakeApiHandler.accounts = {"alice": "secret"}
    FakeApiHandler.admins = set()
    FakeApiHandler.refresh_tokens = set()
    FakeApiHandler.given = 0
    FakeApiHandler.logouts = []
    server = HTTPServer(("127.0.0.1", 0), FakeApiHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://localhost:{server.server_port}/"
    server.shutdown()
    server.server_close()


def test_a_login_opens_the_session_with_the_token(api_url: str) -> None:
    auth = HttpAuthService(ApiClient(api_url))

    assert auth.login("alice", "secret") is AuthResult.OK
    assert auth.session.player == "alice"
    assert auth.session.token == "access-alice-1"
    assert auth.session.refresh_token == "refresh-alice-1"
    assert auth.session.is_admin is False


def test_an_admin_login_stores_the_admin_role(api_url: str) -> None:
    FakeApiHandler.admins.add("alice")
    auth = HttpAuthService(ApiClient(api_url))

    assert auth.login("alice", "secret") is AuthResult.OK
    assert auth.session.is_admin is True


def test_a_wrong_password_is_refused(api_url: str) -> None:
    auth = HttpAuthService(ApiClient(api_url))

    assert auth.login("alice", "nope") is AuthResult.WRONG_CREDENTIALS
    assert auth.session.player is None
    assert auth.session.token is None


def test_a_registration_logs_the_player_in(api_url: str) -> None:
    auth = HttpAuthService(ApiClient(api_url))

    assert auth.register("bob", "pw") is AuthResult.OK
    assert auth.session.player == "bob"
    assert (auth.session.token, auth.session.refresh_token) == ("access-bob-1", "refresh-bob-1")


def test_a_taken_pseudo_can_not_be_registered(api_url: str) -> None:
    assert HttpAuthService(ApiClient(api_url)).register("alice", "other") is AuthResult.PSEUDO_TAKEN


def test_a_pseudo_with_an_underscore_is_refused(api_url: str) -> None:
    assert HttpAuthService(ApiClient(api_url)).register("jean_pierre", "pw") is AuthResult.INVALID_PSEUDO


def test_an_api_that_does_not_answer_is_reported() -> None:
    # Port 9 (discard) has no API on this computer.
    auth = HttpAuthService(ApiClient("http://127.0.0.1:9"))

    assert auth.login("alice", "secret") is AuthResult.SERVER_UNREACHABLE
    assert auth.register("alice", "secret") is AuthResult.SERVER_UNREACHABLE


# --- the tokens: a short access token, renewed with the refresh token while the game is played ---


def logged(api_url: str) -> HttpAuthService:
    auth = HttpAuthService(ApiClient(api_url))
    auth.login("alice", "secret")
    return auth


def test_the_access_token_is_sent_as_it_is(api_url: str) -> None:
    assert logged(api_url).token() == "access-alice-1"


def test_a_refresh_gives_new_tokens_and_uses_the_refresh_token_once(api_url: str) -> None:
    auth = logged(api_url)

    assert auth.refresh() is True

    assert (auth.session.token, auth.session.refresh_token) == ("access-alice-2", "refresh-alice-2")
    assert "refresh-alice-1" not in FakeApiHandler.refresh_tokens


def test_two_requests_refused_at_once_renew_the_tokens_once(api_url: str) -> None:
    auth = logged(api_url)
    assert auth.refresh("access-alice-1") is True  # the first request renews the tokens

    # The second one was refused with the same old token: it is sent again with the new one,
    # the used refresh token is not sent (the API would refuse it and end the session).
    assert auth.refresh("access-alice-1") is True

    assert (auth.session.token, auth.session.refresh_token) == ("access-alice-2", "refresh-alice-2")
    assert auth.session.expired is False
    assert auth.session.is_admin is False


def test_a_refused_refresh_ends_the_session(api_url: str) -> None:
    auth = logged(api_url)
    auth.session.is_admin = True
    FakeApiHandler.refresh_tokens.clear()

    assert auth.refresh() is False

    assert auth.session.expired is True
    assert (auth.session.token, auth.session.refresh_token) == (None, None)
    assert auth.session.is_admin is False


def test_an_api_that_does_not_answer_keeps_the_session() -> None:
    auth = HttpAuthService(ApiClient("http://127.0.0.1:9"))
    auth.session.token, auth.session.refresh_token = "access", "refresh"

    assert auth.refresh() is False

    assert auth.session.expired is False
    assert auth.session.refresh_token == "refresh"


def test_a_logout_ends_the_session_in_the_api(api_url: str) -> None:
    auth = logged(api_url)
    auth.session.is_admin = True
    auth.session.partner = "bob"

    auth.logout()

    assert FakeApiHandler.logouts == ["refresh-alice-1"]
    assert (auth.session.token, auth.session.refresh_token) == (None, None)
    assert (auth.session.player, auth.session.partner) == (None, None)
    assert auth.session.expired is False


def test_a_new_login_starts_a_new_session(api_url: str) -> None:
    auth = logged(api_url)
    auth.expire()

    auth.login("alice", "secret")

    assert auth.session.expired is False
    assert auth.token() == "access-alice-2"
