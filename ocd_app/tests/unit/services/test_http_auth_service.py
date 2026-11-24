import json
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, ClassVar

import pytest
from ocd_app.services.ApiClient import ApiClient
from ocd_app.services.AuthResult import AuthResult
from ocd_app.services.HttpAuthService import HttpAuthService


class FakeApiHandler(BaseHTTPRequestHandler):
    """A tiny API: accounts in memory, "_" refused in the pseudos like the real one."""

    accounts: ClassVar[dict[str, str]] = {}
    refresh_status: ClassVar[int] = 200
    refreshed: ClassVar[int] = 0

    def do_POST(self) -> None:
        if self.path == "/auth/refresh":
            type(self).refreshed += 1
            if self.refresh_status == 200:
                self._answer(200, {"access_token": "token-renewed", "expires_in": 86400})
            else:
                self._answer(self.refresh_status, {"detail": "refused"})
            return
        length = int(self.headers["Content-Length"])
        body: dict[str, str] = json.loads(self.rfile.read(length))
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
                self._answer(200, {"access_token": f"token-{pseudo}", "expires_in": 86400, "token_type": "bearer"})
            else:
                self._answer(401, {"detail": "wrong"})
        else:
            self._answer(404, {})

    def _answer(self, status: int, body: dict[str, Any]) -> None:
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep the test output quiet."""


@pytest.fixture
def api_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    # A proxy that doesn't exist: a local API must be called without it.
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    FakeApiHandler.accounts = {"alice": "secret"}
    FakeApiHandler.refresh_status = 200
    FakeApiHandler.refreshed = 0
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
    assert auth.session.token == "token-alice"


def test_a_wrong_password_is_refused(api_url: str) -> None:
    auth = HttpAuthService(ApiClient(api_url))

    assert auth.login("alice", "nope") is AuthResult.WRONG_CREDENTIALS
    assert auth.session.player is None
    assert auth.session.token is None


def test_a_registration_logs_the_player_in(api_url: str) -> None:
    auth = HttpAuthService(ApiClient(api_url))

    assert auth.register("bob", "pw") is AuthResult.OK
    assert auth.session.player == "bob"
    assert auth.session.token == "token-bob"


def test_a_taken_pseudo_can_not_be_registered(api_url: str) -> None:
    assert HttpAuthService(ApiClient(api_url)).register("alice", "other") is AuthResult.PSEUDO_TAKEN


def test_a_pseudo_with_an_underscore_is_refused(api_url: str) -> None:
    assert HttpAuthService(ApiClient(api_url)).register("jean_pierre", "pw") is AuthResult.INVALID_PSEUDO


def test_an_api_that_does_not_answer_is_reported() -> None:
    # Port 9 (discard) has no API on this computer.
    auth = HttpAuthService(ApiClient("http://127.0.0.1:9"))

    assert auth.login("alice", "secret") is AuthResult.SERVER_UNREACHABLE
    assert auth.register("alice", "secret") is AuthResult.SERVER_UNREACHABLE


# --- the token: renewed while the game is played, the session ends when it has expired ----------


def logged(api_url: str, expires_in: timedelta) -> HttpAuthService:
    auth = HttpAuthService(ApiClient(api_url))
    auth.login("alice", "secret")
    auth.session.expires_at = datetime.now(UTC) + expires_in
    return auth


def test_a_login_keeps_when_the_token_expires(api_url: str) -> None:
    auth = HttpAuthService(ApiClient(api_url))
    auth.login("alice", "secret")

    assert auth.session.expires_at is not None
    assert timedelta(hours=23) < auth.session.expires_at - datetime.now(UTC) <= timedelta(hours=24)


def test_a_token_far_from_its_expiry_is_kept(api_url: str) -> None:
    auth = logged(api_url, timedelta(hours=5))

    assert auth.token() == "token-alice"
    assert FakeApiHandler.refreshed == 0


def test_a_token_that_expires_soon_is_renewed(api_url: str) -> None:
    auth = logged(api_url, timedelta(minutes=30))

    assert auth.token() == "token-renewed"
    assert auth.session.expires_at is not None
    assert auth.session.expires_at - datetime.now(UTC) > timedelta(hours=23)


def test_an_expired_token_ends_the_session(api_url: str) -> None:
    auth = logged(api_url, timedelta(seconds=-1))

    assert auth.token() is None
    assert auth.session.expired is True
    assert FakeApiHandler.refreshed == 0


def test_a_renewal_refused_by_the_api_ends_the_session(api_url: str) -> None:
    FakeApiHandler.refresh_status = 401
    auth = logged(api_url, timedelta(minutes=30))

    assert auth.token() is None
    assert auth.session.expired is True


def test_an_api_that_does_not_answer_keeps_the_valid_token() -> None:
    auth = HttpAuthService(ApiClient("http://127.0.0.1:9"))
    auth.session.token = "token-alice"
    auth.session.expires_at = datetime.now(UTC) + timedelta(minutes=30)

    assert auth.token() == "token-alice"
    assert auth.session.expired is False


def test_a_new_login_starts_a_new_session(api_url: str) -> None:
    auth = logged(api_url, timedelta(seconds=-1))
    auth.token()

    auth.login("alice", "secret")

    assert auth.session.expired is False
    assert auth.token() == "token-alice"
