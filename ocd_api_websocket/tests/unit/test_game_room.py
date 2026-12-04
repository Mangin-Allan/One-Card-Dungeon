import asyncio
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from ocd_api_websocket.realtime.GameRoom import GameRoom
from ocd_api_websocket.realtime.lobby_manager import DifficultyMode, LaunchMode, Party


class TestGameRoom:
    @patch("ocd_api_websocket.realtime.GameRoom.GameManager")
    @patch("ocd_api_websocket.realtime.GameRoom.PlayerFactory")
    def test_restart_resets_the_board_turn_number(
        self, _mock_factory: MagicMock, mock_gm: MagicMock
    ) -> None:
        board = MagicMock()
        board.turn_number = 8
        board.reset_turn_number.side_effect = lambda: setattr(board, "turn_number", 1)
        game_manager = MagicMock()
        game_manager.board = board
        mock_gm.new_game.return_value = game_manager
        party = Party(
            party_id="p1",
            leader="Alice",
            members=["Alice"],
            selected_classes={"Alice": "Warrior"},
        )
        room = GameRoom("r1", party)

        room.restart()

        board.reset_turn_number.assert_called_once_with()
        assert board.turn_number == 1

    @patch("ocd_api_websocket.realtime.GameRoom.GameManager")
    @patch("ocd_api_websocket.realtime.GameRoom.PlayerFactory")
    def test_init_new_game_standard_difficulty(
        self, mock_factory: MagicMock, mock_gm: MagicMock
    ) -> None:
        mock_factory.create_default.side_effect = lambda cls: f"player_{cls}"
        party = Party(
            party_id="p1",
            leader="Alice",
            members=["Alice", "Bob"],
            difficulty=DifficultyMode.MEDIUM,
            selected_classes={"Alice": "Warrior", "Bob": "Witch"},
        )

        room = GameRoom("r1", party)

        assert room.room_id == "r1"
        assert room.player_pseudos == ["Alice", "Bob"]
        assert room.player_classes == ["Warrior", "Witch"]
        assert room.active_player_index == 0
        mock_gm.new_game.assert_called_once()
        call_kwargs = mock_gm.new_game.call_args.kwargs
        assert "twoPlayer" in call_kwargs["map_path"]
        assert "DifficultyMapMedium.json" in call_kwargs["map_path"]
        assert call_kwargs["players"] == ["player_Warrior", "player_Witch"]

    @patch("ocd_api_websocket.realtime.GameRoom.GameManager")
    @patch("ocd_api_websocket.realtime.GameRoom.PlayerFactory")
    def test_init_new_game_personalized_map_cleans_temp_file(
        self, mock_factory: MagicMock, mock_gm: MagicMock
    ) -> None:
        created_paths: list[str] = []

        def fake_new_game(map_path: str, players: list[Any]) -> MagicMock:
            created_paths.append(map_path)
            return MagicMock()

        mock_gm.new_game.side_effect = fake_new_game
        party = Party(
            party_id="p1",
            leader="Alice",
            members=["Alice"],
            difficulty=DifficultyMode.PERSONALIZED,
            custom_map_data={"tiles": [[0]]},
            selected_classes={"Alice": "Ranger"},
        )

        GameRoom("r2", party)

        assert len(created_paths) == 1
        import os
        assert not os.path.exists(created_paths[0])

    @patch("ocd_api_websocket.realtime.GameRoom.PlayerFactory")
    def test_init_new_game_validation_errors(self, _mock_factory: MagicMock) -> None:
        party_no_class = Party(
            party_id="p1",
            leader="Alice",
            members=["Alice"],
            selected_classes={"Alice": None},
        )
        with pytest.raises(ValueError, match="n'a pas sélectionné de classe"):
            GameRoom("r1", party_no_class)

        party_no_custom_map = Party(
            party_id="p1",
            leader="Alice",
            members=["Alice"],
            difficulty=DifficultyMode.PERSONALIZED,
            custom_map_data=None,
            selected_classes={"Alice": "Warrior"},
        )
        with pytest.raises(ValueError, match="carte personnalisée"):
            GameRoom("r1", party_no_custom_map)

    @patch("ocd_api_websocket.realtime.GameRoom.GameManager")
    def test_init_from_save_nominal_and_errors(self, mock_gm: MagicMock) -> None:
        p0 = type("Warrior", (), {})()
        p1 = type("Barbarian", (), {})()
        fake_gm = SimpleNamespace(board=SimpleNamespace(current_map=SimpleNamespace(players=[p0, p1])))
        mock_gm.from_save.return_value = fake_gm

        party = Party(
            party_id="p1",
            leader="Alice",
            members=["Alice", "Charlie"],
            launch_mode=LaunchMode.LOAD,
            save_data={"player_pseudos": ["Alice", "Bob"], "level": 2},
        )
        room = GameRoom("r_load", party)

        assert room.player_classes == ["Warrior", "Barbarian"]
        assert "player_pseudos" not in mock_gm.from_save.call_args.kwargs["save_json"]

        # Erreur : sauvegarde absente
        party.save_data = None
        with pytest.raises(ValueError, match="données de sauvegarde"):
            GameRoom("r_err1", party)

        # Erreur : chef non présent dans la sauvegarde
        party.save_data = {"player_pseudos": ["Bob"]}
        with pytest.raises(ValueError, match="ne faisait pas partie"):
            GameRoom("r_err2", party)

        # Erreur : mauvais nombre de joueurs
        party.save_data = {"player_pseudos": ["Alice"]}
        party.members = ["Alice"]
        with pytest.raises(ValueError, match="nécessite 2 joueur"):
            GameRoom("r_err3", party)

    @patch("ocd_api_websocket.realtime.GameRoom.GameManager")
    @patch("ocd_api_websocket.realtime.GameRoom.PlayerFactory")
    def test_get_player_index_and_messaging(
        self, mock_factory: MagicMock, mock_gm: MagicMock
    ) -> None:
        party = Party(
            party_id="p1",
            leader="Alice",
            members=["Alice", "Bob"],
            selected_classes={"Alice": "Warrior", "Bob": "Witch"},
        )
        room = GameRoom("r1", party)

        assert room.get_player_index_by_pseudo("Alice") == 0
        assert room.get_player_index_by_pseudo("Bob") == 1
        assert room.get_player_index_by_pseudo("Unknown") is None

        emit_mock = AsyncMock()
        room.set_emitter(emit_mock)
        room.sids = {0: "sid-alice", 1: "sid-bob"}

        asyncio.run(room.broadcast({"type": "PING"}))
        assert emit_mock.await_count == 2
        emit_mock.assert_any_await("sid-alice", {"type": "PING"})
        emit_mock.assert_any_await("sid-bob", {"type": "PING"})

        emit_mock.reset_mock()
        asyncio.run(room.send_to_player(0, {"type": "PRIVATE"}))
        emit_mock.assert_awaited_once_with("sid-alice", {"type": "PRIVATE"})