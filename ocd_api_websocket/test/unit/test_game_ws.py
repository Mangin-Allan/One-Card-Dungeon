import asyncio
from ctypes import ArgumentError
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from ocd_api_websocket.ws.game_ws import _next_alive_player_index
from ocd_api_websocket.ws.game_ws import router as game_ws_router
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice


def _make_fake_room(num_players: int = 2) -> Any:
    players = [SimpleNamespace(hp=10) for _ in range(num_players)]
    gm = MagicMock()
    gm.board = SimpleNamespace(current_map=SimpleNamespace(players=players))
    gm.state = MagicMock(spec=StateRollDice)
    gm.serialise.return_value = '{"level": 0}'

    serializer = MagicMock()
    serializer.build_full_snapshot.return_value = {"current_state": "StateRollDice"}
    serializer.compute_delta.return_value = {"type": "STATE_DELTA", "changes": {"ok": True}}

    room = SimpleNamespace(
        room_id="r1",
        player_pseudos=["Alice", "Bob"][:num_players],
        game_manager=gm,
        sockets={},
        lock=asyncio.Lock(),
        active_player_index=0,
        rolled_players=set[int](),
        assigned_players=set[int](),
        rewarded_players=set[int](),
        serializer=serializer,
    )

    async def broadcast(payload: dict[str, Any]) -> None:
        for ws in list(room.sockets.values()):
            await ws.send_json(payload)

    async def send_to_player(idx: int, payload: dict[str, Any]) -> None:
        ws = room.sockets.get(idx)
        if ws:
            await ws.send_json(payload)

    room.broadcast = broadcast
    room.send_to_player = send_to_player
    return room


class TestGameWebSocket:
    def test_next_alive_player_index(self) -> None:
        players: Any = [SimpleNamespace(hp=0), SimpleNamespace(hp=5), SimpleNamespace(hp=8)]
        assert _next_alive_player_index(players, 0) == 1
        assert _next_alive_player_index(players, 2) == 2
        assert _next_alive_player_index([SimpleNamespace(hp=0)], 0) is None

    def test_connection_rejection_invalid_room_or_player(self) -> None:
        app = FastAPI()
        app.include_router(game_ws_router)
        room = _make_fake_room(num_players=1)
        room_mgr = MagicMock()
        room_mgr.get_room.side_effect = lambda rid: room if rid == "r1" else None
        app.state.room_manager = room_mgr

        client = TestClient(app)

        with client.websocket_connect("/ws/game/unknown/0") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "ERROR"
            assert "introuvable" in msg["message"]

        with client.websocket_connect("/ws/game/r1/5") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "ERROR"
            assert "Index de joueur invalide" in msg["message"]

    @patch("ocd_api_websocket.ws.game_ws.ActionFactory.build_action", return_value=MagicMock())
    def test_full_turn_lifecycle_coop(self, _mock_build: MagicMock) -> None:
        app = FastAPI()
        app.include_router(game_ws_router)
        room = _make_fake_room(num_players=2)
        gm = room.game_manager
        app.state.room_manager = SimpleNamespace(get_room=lambda _: room)

        client = TestClient(app)
        with client.websocket_connect("/ws/game/r1/0") as ws0, client.websocket_connect("/ws/game/r1/1") as ws1:
            snap0 = ws0.receive_json()
            snap1 = ws1.receive_json()
            assert snap0["type"] == "FULL_STATE"
            assert snap1["room_id"] == "r1"

            # 1. SAVE_GAME
            ws0.send_json({"action": "SAVE_GAME"})
            saved = ws0.receive_json()
            assert saved["type"] == "GAME_SAVED"
            assert saved["save_data"]["player_pseudos"] == ["Alice", "Bob"]

            # 2. ROLL_DICE par J0 puis J1 -> avance state
            ws0.send_json({"action": "ROLL_DICE"})
            assert ws0.receive_json()["type"] == "STATE_DELTA"
            assert ws1.receive_json()["type"] == "STATE_DELTA"
            assert gm.next.call_count == 0

            ws1.send_json({"action": "ROLL_DICE"})
            ws0.receive_json()
            ws1.receive_json()
            assert gm.next.call_count == 1

            # 3. ASSIGN_DICE par J0 puis J1 -> active_player_index = 0
            gm.state = MagicMock(spec=StateAssignDice)
            ws0.send_json({"action": "ASSIGN_DICE", "move_dice_index": 0, "attack_dice_index": 1, "defense_dice_index": 2})
            ws0.receive_json()
            ws1.receive_json()

            ws1.send_json({"action": "ASSIGN_DICE", "move_dice_index": 0, "attack_dice_index": 1, "defense_dice_index": 2})
            ws0.receive_json()
            ws1.receive_json()
            assert room.active_player_index == 0
            assert gm.next.call_count == 2

            # 4. StatePlayer : J1 tente d'agir hors de son tour -> ERROR
            gm.state = MagicMock(spec=StatePlayer)
            ws1.send_json({"action": "MOVE", "new_x": 1, "new_y": 1})
            err = ws1.receive_json()
            assert err["type"] == "ERROR"
            assert "pas votre tour" in err["message"]

            # J0 termine son tour -> passe à J1 (active_player_index = 1)
            ws0.send_json({"action": "NEXT_PHASE"})
            ws0.receive_json()
            ws1.receive_json()
            assert room.active_player_index == 1

            # J1 termine son tour -> fin du tour joueurs, reset et gm.next()
            ws1.send_json({"action": "NEXT_PHASE"})
            ws0.receive_json()
            ws1.receive_json()
            assert room.active_player_index == 0
            assert room.rolled_players == set()
            assert gm.next.call_count == 3

            # 5. StateEndLvl : récompenses pour les 2 joueurs puis NEXT_PHASE
            gm.state = MagicMock(spec=StateEndLvl)
            ws0.send_json({"action": "REWARD_HP"})
            ws0.receive_json()
            ws1.receive_json()
            ws1.send_json({"action": "REWARD_STAT", "attack": 1})
            ws0.receive_json()
            ws1.receive_json()

            ws0.send_json({"action": "NEXT_PHASE"})
            ws0.receive_json()
            ws1.receive_json()
            assert room.rewarded_players == set()
            assert gm.next.call_count == 4

    @patch("ocd_api_websocket.ws.game_ws.ActionFactory.build_action", side_effect=ArgumentError("Bad params"))
    def test_action_error_sent_to_sender(self, _mock_build: MagicMock) -> None:
        app = FastAPI()
        app.include_router(game_ws_router)
        room = _make_fake_room(num_players=1)
        room.game_manager.state = MagicMock(spec=StatePlayer)
        app.state.room_manager = SimpleNamespace(get_room=lambda _: room)

        client = TestClient(app)
        with client.websocket_connect("/ws/game/r1/0") as ws:
            ws.receive_json()  # FULL_STATE
            ws.send_json({"action": "INVALID"})
            err = ws.receive_json()
            assert err["type"] == "ERROR"
            assert err["error_code"] == "ArgumentError"