from unittest.mock import MagicMock, patch

import pytest
from ocd_api_websocket.realtime.lobby_manager import Party
from ocd_api_websocket.realtime.RoomManager import RoomManager


class TestRoomManager:
    def _party(self) -> Party:
        return Party(party_id="p1", leader="Alice", members=["Alice"], selected_classes={"Alice": "Warrior"})

    @patch("ocd_api_websocket.realtime.RoomManager.GameRoom")
    def test_create_get_list_remove_room(self, mock_game_room: MagicMock) -> None:
        fake_room = MagicMock()
        mock_game_room.return_value = fake_room

        manager = RoomManager()
        created = manager.create_room(self._party(), room_id="room123")

        assert created is fake_room
        mock_game_room.assert_called_once()
        assert manager.get_room("room123") is fake_room
        assert manager.get_room("unknown") is None
        assert manager.list_rooms() == [fake_room]

        assert manager.remove_room("room123") is True
        assert manager.remove_room("room123") is False
        assert manager.list_rooms() == []

    @patch("ocd_api_websocket.realtime.RoomManager.GameRoom")
    def test_create_room_auto_id_and_duplicate_raises(self, mock_game_room: MagicMock) -> None:
        manager = RoomManager()
        manager.create_room(self._party(), room_id="dup")

        with pytest.raises(ValueError, match="existe déjà"):
            manager.create_room(self._party(), room_id="dup")

        auto_room = manager.create_room(self._party())
        assert auto_room is not None
        assert len(manager.list_rooms()) == 2