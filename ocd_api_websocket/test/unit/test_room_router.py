from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from ocd_api_websocket.rest.rooms import router as rooms_router
from ocd_api_websocket.realtime.lobby_manager import DifficultyMode, LaunchMode, Party


def _create_test_app() -> tuple[FastAPI, MagicMock, MagicMock]:
    app = FastAPI()
    app.include_router(rooms_router)
    lobby_manager = MagicMock()
    lobby_manager.notify_player = AsyncMock()
    room_manager = MagicMock()
    app.state.lobby_manager = lobby_manager
    app.state.room_manager = room_manager
    return app, lobby_manager, room_manager


class TestRoomsRouter:
    @patch("ocd_api_websocket.rest.rooms.LobbyManager.available_classes", return_value=["Warrior", "Witch"])
    def test_get_game_options(self, _mock_classes: MagicMock) -> None:
        app, _, _ = _create_test_app()
        client = TestClient(app)

        res = client.get("/api/rooms/options")
        assert res.status_code == 200
        assert res.json() == {
            "classes": ["Warrior", "Witch"],
            "difficulties": [d.value for d in DifficultyMode],
        }

    def test_create_room_nominal_coop(self) -> None:
        app, lobby_mgr, room_mgr = _create_test_app()
        party = Party(party_id="p1", leader="Alice", members=["Alice", "Bob"])
        lobby_mgr.get_party.return_value = party

        fake_room = SimpleNamespace(
            room_id="r42",
            launch_mode=LaunchMode.NEW_GAME,
            difficulty=DifficultyMode.MEDIUM,
            player_pseudos=["Alice", "Bob"],
            player_classes=["Warrior", "Witch"],
            sockets={0: MagicMock()},
            game_manager=SimpleNamespace(state=type("StateRollDice", (), {})()),
        )
        room_mgr.create_room.return_value = fake_room

        client = TestClient(app)
        res = client.post("/api/rooms/", json={"party_id": "p1", "requester_pseudo": "Alice"})

        assert res.status_code == 201
        body = res.json()
        assert body["room_id"] == "r42"
        assert body["current_state"] == "StateRollDice"
        assert len(body["slots"]) == 2
        assert body["slots"][0]["connected"] is True
        assert body["slots"][1]["connected"] is False
        assert body["slots"][0]["ws_url"].endswith("/ws/game/r42/0")
        assert lobby_mgr.notify_player.await_count == 2

    def test_create_room_errors(self) -> None:
        app, lobby_mgr, room_mgr = _create_test_app()
        client = TestClient(app)

        # 404 : party introuvable
        lobby_mgr.get_party.return_value = None
        res_404 = client.post("/api/rooms/", json={"party_id": "unknown", "requester_pseudo": "Alice"})
        assert res_404.status_code == 404

        # 403 : non-leader
        lobby_mgr.get_party.return_value = Party(party_id="p1", leader="Alice", members=["Alice", "Bob"])
        res_403 = client.post("/api/rooms/", json={"party_id": "p1", "requester_pseudo": "Bob"})
        assert res_403.status_code == 403

        # 400 : erreur métier lors de la création de salle
        room_mgr.create_room.side_effect = ValueError("Classe manquante")
        res_400 = client.post("/api/rooms/", json={"party_id": "p1", "requester_pseudo": "Alice"})
        assert res_400.status_code == 400
        assert "Classe manquante" in res_400.json()["detail"]

    def test_list_and_get_room(self) -> None:
        app, _, room_mgr = _create_test_app()
        fake_room = SimpleNamespace(
            room_id="r1",
            launch_mode=LaunchMode.NEW_GAME,
            difficulty=DifficultyMode.EASY,
            player_pseudos=["Alice"],
            player_classes=["Ranger"],
            sockets={},
            game_manager=SimpleNamespace(state=type("StatePlayer", (), {})()),
        )
        room_mgr.list_rooms.return_value = [fake_room]
        room_mgr.get_room.side_effect = lambda rid: fake_room if rid == "r1" else None

        client = TestClient(app)
        assert len(client.get("/api/rooms/").json()) == 1
        assert client.get("/api/rooms/r1").status_code == 200
        assert client.get("/api/rooms/missing").status_code == 404