import json
import threading
from collections.abc import Iterator
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, ClassVar
from urllib.parse import parse_qs, urlsplit

import pytest
from ocd_app.services.ApiClient import ApiClient
from ocd_app.services.FakeAuthService import FakeAuthService
from ocd_app.services.HttpSaveService import HttpSaveService
from ocd_app.services.SaveSummary import SaveSummary
from ocd_app.services.Session import Session

TOKEN = "token-alice"


class FakeApiHandler(BaseHTTPRequestHandler):
    """A tiny API for /saves and /players, the token of alice only, like the real one."""

    saves: ClassVar[dict[int, dict[str, Any]]] = {}
    players: ClassVar[dict[str, int]] = {}
    requests: ClassVar[list[tuple[str, str, Any]]] = []

    def do_GET(self) -> None:
        self._handle("GET")

    def do_POST(self) -> None:
        self._handle("POST")

    def do_PUT(self) -> None:
        self._handle("PUT")

    def do_DELETE(self) -> None:
        self._handle("DELETE")

    def _handle(self, method: str) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length)) if length else None
        self.requests.append((method, self.path, body))
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            self._answer(401, {"detail": "Not authenticated"})
            return
        url = urlsplit(self.path)
        parts = [part for part in url.path.split("/") if part]
        if parts == ["players"]:
            username = parse_qs(url.query)["username"][0]
            if username in self.players:
                self._answer(200, {"id": self.players[username], "username": username})
            else:
                self._answer(404, {"detail": "Player not found"})
        elif parts == ["saves", "search"] and method == "POST":
            # Like the SQL filter of the API: player2 = value, or IS NULL for None.
            wanted = body["filters"]["value"]
            listed = [
                {**save, "data": None}
                for save in self.saves.values()
                if save["id_player_2"] == (None if wanted is None else int(wanted))
            ]
            self._answer(200, {"data": listed, "page": 1, "total_page": 1})
        elif parts == ["saves"] and method == "POST":
            save_id = len(self.saves) + 1
            self.saves[save_id] = self._row(save_id, body)
            self._answer(200, self.saves[save_id])
        elif len(parts) == 2 and parts[1].isdigit() and int(parts[1]) in self.saves:
            save_id = int(parts[1])
            if method == "GET":
                self._answer(200, self.saves[save_id])
            elif method == "PUT":
                self.saves[save_id] = self._row(save_id, body)
                self._answer(200, self.saves[save_id])
            else:
                del self.saves[save_id]
                self._answer(200, True)
        else:
            self._answer(404, {"detail": "Save not found"})

    @classmethod
    def _row(cls, save_id: int, body: dict[str, Any]) -> dict[str, Any]:
        names = {player_id: name for name, player_id in cls.players.items()}
        return {
            "id": save_id,
            "name": body["name"],
            "id_player_1": 1,
            "id_player_2": body["id_player_2"],
            "players": [names[player] for player in (1, body["id_player_2"]) if player is not None],
            "data": body["data"],
            "saved_at": "2026-11-20T10:00:00+00:00",
            "is_crash": body.get("is_crash", False),
            "id_base_save": body.get("id_base_save"),
        }

    def _answer(self, status: int, body: object) -> None:
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep the test output quiet."""


@pytest.fixture
def client() -> Iterator[ApiClient]:
    FakeApiHandler.saves = {}
    FakeApiHandler.players = {"alice": 1, "bob": 2}
    FakeApiHandler.requests = []
    server = HTTPServer(("127.0.0.1", 0), FakeApiHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield ApiClient(f"http://localhost:{server.server_port}")
    server.shutdown()
    server.server_close()


def make(client: ApiClient, partner: str | None = None, token: str | None = TOKEN) -> HttpSaveService:
    auth = FakeAuthService()
    auth.session = Session(player="alice", partner=partner, token=token)
    return HttpSaveService(auth, client)


def test_a_new_game_is_created_then_listed_and_read(client: ApiClient) -> None:
    service = make(client)

    save_id = service.save(None, "game_3f9a1c2e", '{"lvl": 1}')

    assert save_id == 1
    assert service.list_saves() == [
        SaveSummary(1, "game_3f9a1c2e", datetime(2026, 11, 20, 10, tzinfo=UTC), ("alice",))
    ]
    assert service.load(1) == '{"lvl": 1}'


def test_the_list_asks_the_newest_saves_first(client: ApiClient) -> None:
    make(client).list_saves()

    method, path, body = FakeApiHandler.requests[-1]
    assert (method, path) == ("POST", "/saves/search")
    assert body["order"] == {"saved_at": "DEC"}


def test_saving_a_saved_game_again_replaces_it(client: ApiClient) -> None:
    service = make(client)
    save_id = service.save(None, "game", "v1")

    assert service.save(save_id, "game", "v2") == save_id
    assert service.load(save_id) == "v2"
    assert len(service.list_saves()) == 1


def test_the_crash_copy_of_a_game_is_kept_beside_its_save(client: ApiClient) -> None:
    service = make(client)
    save_id = service.save(None, "game", "turn 1")
    assert save_id is not None

    crash_id = service.save_crash(None, save_id, "game", "turn 4")

    assert crash_id == 2
    assert FakeApiHandler.requests[-1][2] == {
        "name": "game", "data": "turn 4", "is_crash": True, "id_base_save": save_id, "id_player_2": None
    }
    crash = next(save for save in service.list_saves() if save.is_crash)
    assert (crash.id, crash.base_id) == (crash_id, save_id)
    assert service.load(crash_id) == "turn 4"


def test_the_crash_copy_is_replaced_at_each_turn(client: ApiClient) -> None:
    service = make(client)
    crash_id = service.save_crash(None, None, "game", "turn 1")

    assert service.save_crash(crash_id, None, "game", "turn 2") == crash_id
    assert FakeApiHandler.requests[-1][:2] == ("PUT", f"/saves/{crash_id}")


def test_a_save_made_by_the_player_is_not_a_crash_copy(client: ApiClient) -> None:
    make(client).save(None, "game", "{}")

    assert "is_crash" not in FakeApiHandler.requests[-1][2]
    assert FakeApiHandler.saves[1]["is_crash"] is False


def test_the_partner_is_sent_as_player_2(client: ApiClient) -> None:
    make(client, partner="bob").save(None, "game", "{}")

    assert FakeApiHandler.saves[1]["id_player_2"] == 2


def test_the_list_shows_the_players_of_each_save(client: ApiClient) -> None:
    service = make(client, partner="bob")
    service.save(None, "game", "{}")

    (save,) = service.list_saves()

    assert save.players == ("alice", "bob")
    assert save.title == "alice"
    assert save.is_multiplayer


def test_an_unknown_partner_fails_the_save(client: ApiClient) -> None:
    assert make(client, partner="ghost").save(None, "game", "{}") is None
    assert FakeApiHandler.saves == {}


def test_a_save_can_be_deleted(client: ApiClient) -> None:
    service = make(client)
    save_id = service.save(None, "game", "{}")
    assert save_id is not None

    assert service.delete(save_id) is True
    assert service.list_saves() == []
    assert service.delete(save_id) is False


def test_without_a_valid_token_nothing_works(client: ApiClient) -> None:
    service = make(client, token=None)

    assert service.save(None, "game", "{}") is None
    assert service.list_saves() == []
    assert service.load(1) is None
    assert service.delete(1) is False


def test_an_api_that_does_not_answer_is_reported() -> None:
    service = make(ApiClient("http://127.0.0.1:9"))

    assert service.list_saves() == []
    assert service.save(None, "game", "{}") is None


def test_alone_only_the_solo_saves_are_listed(client: ApiClient) -> None:
    make(client).save(None, "solo", "{}")
    make(client, partner="bob").save(None, "with bob", "{}")

    assert [save.name for save in make(client).list_saves()] == ["solo"]
    assert FakeApiHandler.requests[-1][2]["filters"] == {"field": "id_player_2", "value": None}


def test_in_a_party_only_the_saves_with_this_partner_are_listed(client: ApiClient) -> None:
    FakeApiHandler.players["carol"] = 3
    make(client).save(None, "solo", "{}")
    make(client, partner="bob").save(None, "with bob", "{}")
    make(client, partner="carol").save(None, "with carol", "{}")

    assert [save.name for save in make(client, partner="bob").list_saves()] == ["with bob"]
    assert [save.name for save in make(client, partner="carol").list_saves()] == ["with carol"]


def test_an_unknown_partner_lists_nothing(client: ApiClient) -> None:
    make(client, partner="bob").save(None, "with bob", "{}")

    assert make(client, partner="ghost").list_saves() == []


def test_a_token_refused_by_the_api_ends_the_session(client: ApiClient) -> None:
    service = make(client, token="expired-token")

    assert service.list_saves() == []

    assert service.session.expired is True
    assert service.session.token is None


class RenewingAuth(FakeAuthService):
    """A session whose access token has expired, renewed by the refresh token if it is still valid."""

    def __init__(self, refresh_works: bool) -> None:
        super().__init__()
        self.session = Session(player="alice", token="expired-access", refresh_token="refresh")
        self.refresh_works = refresh_works
        self.refreshed = 0

    def refresh(self, failed_token: str | None = None) -> bool:
        self.refreshed += 1
        if not self.refresh_works:
            self.expire()
            return False
        self.session.token = TOKEN
        return True


def test_an_expired_access_token_is_renewed_and_the_request_sent_again(client: ApiClient) -> None:
    auth = RenewingAuth(refresh_works=True)
    service = HttpSaveService(auth, client)

    assert service.save(None, "game", "{}") == 1

    assert auth.refreshed == 1
    assert auth.session.expired is False
    assert [request[0] for request in FakeApiHandler.requests] == ["POST", "POST"]


def test_a_session_that_can_not_be_renewed_ends(client: ApiClient) -> None:
    auth = RenewingAuth(refresh_works=False)

    assert HttpSaveService(auth, client).list_saves() == []

    assert auth.refreshed == 1
    assert auth.session.expired is True
