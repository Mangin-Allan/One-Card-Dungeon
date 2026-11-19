import uuid

from ocd_api_websocket.realtime.GameRoom import GameRoom
from ocd_api_websocket.realtime.lobby_manager import Party


class RoomManager:
    """Gestionnaire central en mémoire de toutes les salles de jeu actives."""

    def __init__(self) -> None:
        self.rooms: dict[str, GameRoom] = {}

    def create_room(self, party: Party, room_id: str | None = None) -> GameRoom:
        rid = room_id or str(uuid.uuid4())[:8]
        if rid in self.rooms:
            raise ValueError(f"La salle '{rid}' existe déjà.")

        room = GameRoom(room_id=rid, party=party)
        self.rooms[rid] = room
        return room

    def get_room(self, room_id: str) -> GameRoom | None:
        return self.rooms.get(room_id)

    def list_rooms(self) -> list[GameRoom]:
        return list(self.rooms.values())

    def remove_room(self, room_id: str) -> bool:
        return self.rooms.pop(room_id, None) is not None