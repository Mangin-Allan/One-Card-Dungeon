"""In-memory lifecycle manager for active GameRoom instances."""

import uuid

from ocd_api_websocket.realtime.GameRoom import GameRoom
from ocd_api_websocket.realtime.lobby_manager import Party


class RoomManager:
    """
    Central in-memory registry managing creation, lookup, and removal of active `GameRoom` sessions.

    Attributes:
        rooms (dict[str, GameRoom]): Active game rooms indexed by `room_id`.
    """

    def __init__(self) -> None:
        """Initialize an empty dictionary of active game rooms."""
        self.rooms: dict[str, GameRoom] = {}

    def create_room(self, party: Party, room_id: str | None = None) -> GameRoom:
        """
        Instantiate and register a new `GameRoom` from a configured lobby `Party`.

        Args:
            party (Party): Lobby party containing players, mode, and game settings.
            room_id (str | None): Optional explicit room ID; generates an 8-character UUID prefix if `None`.

        Returns:
            GameRoom: The newly created and registered game room.

        Raises:
            ValueError: If `room_id` is already registered or if `GameRoom` validation fails.
        """
        rid = room_id or str(uuid.uuid4())[:8]
        if rid in self.rooms:
            raise ValueError(f"La salle '{rid}' existe déjà.")

        room = GameRoom(room_id=rid, party=party)
        self.rooms[rid] = room
        return room

    def get_room(self, room_id: str) -> GameRoom | None:
        """
        Retrieve an active game room by its identifier.

        Args:
            room_id (str): Unique identifier of the room.

        Returns:
            GameRoom | None: The matching `GameRoom` if found, otherwise `None`.
        """
        return self.rooms.get(room_id)

    def find_room_of(self, pseudo: str) -> tuple[GameRoom, int] | None:
        """
        Find the game a player is still part of: connected to it, or waited for after a crash.

        A game the player never joined (its screen didn't open) is not kept for them.

        Args:
            pseudo (str): Username of the player.

        Returns:
            tuple[GameRoom, int] | None: The game and the index of the player in it, or None.
        """
        for room in self.rooms.values():
            index = room.get_player_index_by_pseudo(pseudo)
            if index is not None and (index in room.sids or index in room.end_tasks):
                return room, index
        return None

    def list_rooms(self) -> list[GameRoom]:
        """
        Return a snapshot list of all currently active game rooms.

        Returns:
            list[GameRoom]: All registered `GameRoom` instances.
        """
        return list(self.rooms.values())

    def remove_room(self, room_id: str) -> bool:
        """
        Remove a game room from the active registry.

        Args:
            room_id (str): Unique identifier of the room to remove.

        Returns:
            bool: `True` if the room existed and was removed, `False` otherwise.
        """
        return self.rooms.pop(room_id, None) is not None