from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from ocd_api_websocket.realtime.lobby_manager import DifficultyMode, LaunchMode, Party
from ocd_api_websocket.rest.rooms import router as rooms_router


def _make_token(sub: str = "Alice", secret: str = "test-secret") -> str:
    return jwt.encode(
        {"sub": sub, "exp": datetime.now(UTC) + timedelta(hours=1)},
        secret,
        algorithm="HS256",
    )


def _create_test_app() -> tuple[FastAPI, MagicMock, MagicMock]:
    app = FastAPI()
    app.include_router(rooms_router)
    lobby_manager = MagicMock()
    lobby_manager.notify_player = AsyncMock()
    lobby_manager.broadcast_party = AsyncMock()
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

    def test_create_room_nominal_coop(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("AUTH_SECRET_KEY", "test-secret")
        app, lobby_mgr, room_mgr = _create_test_app()
        party = Party(party_id="p1", leader="Alice", members=["Alice", "Bob"], in_setup=True)
        lobby_mgr.get_party.return_value = party

        fake_room = SimpleNamespace(
            room_id="r42",
            launch_mode=LaunchMode.NEW_GAME,
            difficulty=DifficultyMode.MEDIUM,
            player_pseudos=["Alice", "Bob"],
            player_classes=["Warrior", "Witch"],
            sids={0: "sid-alice"},
            game_manager=SimpleNamespace(state=type("StateRollDice", (), {})()),
        )
        room_mgr.create_room.return_value = fake_room

        client = TestClient(app)
        headers = {"Authorization": f"Bearer {_make_token('Alice')}"}
        res = client.post(
            "/api/rooms/",
            json={"party_id": "p1", "requester_pseudo": "Alice"},
            headers=headers,
        )

        assert res.status_code == 201
        body = res.json()
        assert body["room_id"] == "r42"
        assert body["current_state"] == "StateRollDice"
        assert len(body["slots"]) == 2
        assert body["slots"][0]["connected"] is True
        assert body["slots"][1]["connected"] is False
        assert body["slots"][0]["ws_url"].endswith("/ws/game/r42/0")
        assert lobby_mgr.notify_player.await_count == 2
        assert party.in_setup is False
        lobby_mgr.broadcast_party.assert_awaited_once_with(party)

    def test_a_loaded_game_sends_its_save_to_the_players(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("AUTH_SECRET_KEY", "test-secret")
        app, lobby_mgr, room_mgr = _create_test_app()
        save = {"players": [{"name": "Witch"}, {"name": "Barbarian"}]}
        party = Party(
            party_id="p1", leader="Alice", members=["Alice", "Bob"], launch_mode=LaunchMode.LOAD, save_data=save
        )
        lobby_mgr.get_party.return_value = party
        room_mgr.create_room.return_value = SimpleNamespace(
            room_id="r42",
            launch_mode=LaunchMode.LOAD,
            difficulty=DifficultyMode.MEDIUM,
            player_pseudos=["Alice", "Bob"],
            player_classes=["Witch", "Barbarian"],
            sids={},
            game_manager=SimpleNamespace(state=type("StateRollDice", (), {})()),
        )

        res = TestClient(app).post(
            "/api/rooms/",
            json={"party_id": "p1", "requester_pseudo": "Alice"},
            headers={"Authorization": f"Bearer {_make_token('Alice')}"},
        )

        assert res.status_code == 201
        sent = [call.args[1] for call in lobby_mgr.notify_player.await_args_list]
        assert [message["save_data"] for message in sent] == [save, save]
        # La sauvegarde est oubliée : le prochain chargement attendra la nouvelle version
        assert (party.save_id, party.save_data, party.can_start()) == (None, None, False)

    def test_a_personalized_game_sends_its_map_to_the_players(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("AUTH_SECRET_KEY", "test-secret")
        app, lobby_mgr, room_mgr = _create_test_app()
        custom_map = {"grids": []}
        party = Party(
            party_id="p1",
            leader="Alice",
            members=["Alice", "Bob"],
            difficulty=DifficultyMode.PERSONALIZED,
            custom_map_data=custom_map,
        )
        lobby_mgr.get_party.return_value = party
        room_mgr.create_room.return_value = SimpleNamespace(
            room_id="r42",
            launch_mode=LaunchMode.NEW_GAME,
            difficulty=DifficultyMode.PERSONALIZED,
            player_pseudos=["Alice", "Bob"],
            player_classes=["Witch", "Barbarian"],
            sids={},
            game_manager=SimpleNamespace(state=type("StateRollDice", (), {})()),
        )

        res = TestClient(app).post(
            "/api/rooms/",
            json={"party_id": "p1", "requester_pseudo": "Alice"},
            headers={"Authorization": "Bearer " + _make_token("Alice")},
        )

        assert res.status_code == 201
        sent = [call.args[1] for call in lobby_mgr.notify_player.await_args_list]
        assert [message["custom_map_data"] for message in sent] == [custom_map, custom_map]

    def test_create_room_errors(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("AUTH_SECRET_KEY", "test-secret")
        app, lobby_mgr, room_mgr = _create_test_app()
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {_make_token('Alice')}"}

        # 401 : token manquant ou invalide
        res_401 = client.post("/api/rooms/", json={"party_id": "p1", "requester_pseudo": "Alice"})
        assert res_401.status_code == 401

        res_bad_token = client.post(
            "/api/rooms/",
            json={"party_id": "p1", "requester_pseudo": "Alice"},
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        assert res_bad_token.status_code == 401

        # 404 : party introuvable
        lobby_mgr.get_party.return_value = None
        res_404 = client.post(
            "/api/rooms/",
            json={"party_id": "unknown", "requester_pseudo": "Alice"},
            headers=headers,
        )
        assert res_404.status_code == 404

        # 403 : non-leader
        lobby_mgr.get_party.return_value = Party(party_id="p1", leader="Alice", members=["Alice", "Bob"])
        res_403 = client.post(
            "/api/rooms/",
            json={"party_id": "p1", "requester_pseudo": "Bob"},
            headers=headers,
        )
        assert res_403.status_code == 403

        # 400 : erreur métier lors de la création de salle
        room_mgr.create_room.side_effect = ValueError("Classe manquante")
        res_400 = client.post(
            "/api/rooms/",
            json={"party_id": "p1", "requester_pseudo": "Alice"},
            headers=headers,
        )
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
            sids={},
            game_manager=SimpleNamespace(state=type("StatePlayer", (), {})()),
        )
        room_mgr.list_rooms.return_value = [fake_room]
        room_mgr.get_room.side_effect = lambda rid: fake_room if rid == "r1" else None

        client = TestClient(app)
        assert len(client.get("/api/rooms/").json()) == 1
        assert client.get("/api/rooms/r1").status_code == 200
        assert client.get("/api/rooms/missing").status_code == 404