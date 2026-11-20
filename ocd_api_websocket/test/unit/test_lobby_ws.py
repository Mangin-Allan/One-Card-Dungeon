from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from ocd_api_websocket.realtime.lobby_manager import LobbyManager
from ocd_api_websocket.ws.lobby_ws import router as lobby_ws_router


class TestLobbyWebSocket:
    @pytest.fixture(autouse=True)
    def mock_player_types(self) -> Any:
        with patch(
            "ocd_api_websocket.realtime.lobby_manager.PlayerFactory.available_types",
            return_value=["PlayerBase", "Warrior", "Witch", "Ranger"],
        ):
            yield

    def _create_client(self) -> tuple[TestClient, LobbyManager]:
        app = FastAPI()
        app.include_router(lobby_ws_router)
        lobby_manager = LobbyManager()
        app.state.lobby_manager = lobby_manager
        return TestClient(app), lobby_manager

    def test_lobby_invite_and_configuration_flow(self) -> None:
        client, lobby_mgr = self._create_client()

        with client.websocket_connect("/ws/lobby/Alice") as ws_alice, client.websocket_connect("/ws/lobby/Bob") as ws_bob:
            init_a = ws_alice.receive_json()
            init_b = ws_bob.receive_json()
            assert init_a["type"] == "PARTY_UPDATED"
            assert init_b["party"]["leader"] == "Bob"

            # Recherche de joueurs
            ws_alice.send_json({"type": "SEARCH_PLAYERS", "text": "bo"})
            search_res = ws_alice.receive_json()
            assert search_res == {"type": "SEARCH_RESULTS", "players": ["Bob"]}

            # Envoi d'invitation Alice -> Bob
            ws_alice.send_json({"type": "SEND_INVITE", "to": "Bob"})
            sent_msg = ws_alice.receive_json()
            invite_msg = ws_bob.receive_json()
            assert sent_msg["type"] == "INVITE_SENT"
            assert invite_msg["type"] == "PARTY_INVITE"
            assert invite_msg["from"] == "Alice"

            # Acceptation par Bob -> PARTY_UPDATED diffusé aux 2
            ws_bob.send_json({"type": "ACCEPT_INVITE", "invite_id": invite_msg["invite_id"]})
            upd_a = ws_alice.receive_json()
            upd_b = ws_bob.receive_json()
            assert upd_a["party"]["members"] == ["Alice", "Bob"]
            assert upd_b["party"]["members"] == ["Alice", "Bob"]

            # Sélection de classe et difficulté
            ws_bob.send_json({"type": "SELECT_CLASS", "player_class": "Ranger"})
            ws_alice.receive_json()
            upd_cls = ws_bob.receive_json()
            assert upd_cls["party"]["selected_classes"]["Bob"] == "Ranger"

            ws_alice.send_json({"type": "SET_DIFFICULTY", "difficulty": "HARD"})
            upd_diff = ws_alice.receive_json()
            ws_bob.receive_json()
            assert upd_diff["party"]["difficulty"] == "HARD"

            # Mode de lancement
            ws_alice.send_json({"type": "SET_LAUNCH_MODE", "launch_mode": "newGame"})
            upd_mode = ws_alice.receive_json()
            ws_bob.receive_json()
            assert upd_mode["party"]["in_setup"] is True

        # Après fermeture des WebSockets, la déconnexion nettoie les joueurs en ligne
        assert lobby_mgr.online_players == {}

    def test_lobby_decline_and_error_handling(self) -> None:
        client, _ = self._create_client()

        with client.websocket_connect("/ws/lobby/Alice") as ws_alice, client.websocket_connect("/ws/lobby/Bob") as ws_bob:
            ws_alice.receive_json()
            ws_bob.receive_json()

            # Refus d'invitation
            ws_alice.send_json({"type": "SEND_INVITE", "to": "Bob"})
            ws_alice.receive_json()  # INVITE_SENT
            inv = ws_bob.receive_json()  # PARTY_INVITE

            ws_bob.send_json({"type": "DECLINE_INVITE", "invite_id": inv["invite_id"]})
            declined = ws_alice.receive_json()
            assert declined["type"] == "INVITE_DECLINED"
            assert declined["by"] == "Bob"

            # Type inconnu
            ws_alice.send_json({"type": "UNKNOWN_CMD"})
            err_unknown = ws_alice.receive_json()
            assert err_unknown["type"] == "ERROR"
            assert "inconnu" in err_unknown["message"]

            # Champ manquant (KeyError)
            ws_alice.send_json({"type": "SELECT_CLASS"})
            err_key = ws_alice.receive_json()
            assert err_key["type"] == "ERROR"
            assert "player_class" in err_key["message"]

            # Erreur métier (ValueError : inviter soi-même)
            ws_alice.send_json({"type": "SEND_INVITE", "to": "Alice"})
            err_val = ws_alice.receive_json()
            assert err_val["type"] == "ERROR"
            assert "CANNOT_INVITE_SELF" in err_val["message"]