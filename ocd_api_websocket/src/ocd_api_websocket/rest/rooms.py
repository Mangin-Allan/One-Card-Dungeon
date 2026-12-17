"""REST API router for querying game options and managing active multiplayer rooms."""
import os

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from ocd_api_websocket.realtime.GameRoom import GameRoom
from ocd_api_websocket.realtime.lobby_manager import (
    DifficultyMode,
    LaunchMode,
    LobbyManager,
)
from pydantic import BaseModel, Field

_JWT_ALGORITHM = "HS256"


class CreateRoomRequest(BaseModel):
    """
    Request payload for launching a new game room from a configured lobby party.

    Attributes:
        party_id (str): Identifier of the party formed in the lobby.
        requester_pseudo (str): Username of the player starting the game (must be the party leader).
    """
    party_id: str = Field(description="ID de l'équipe formée dans le lobby")
    requester_pseudo: str = Field(description="Pseudo du joueur qui lance la partie (doit être le chef)")


class PlayerSlotInfo(BaseModel):
    """
    Public connection details for a single player slot inside a game room.

    Attributes:
        player_index (int): Zero-based slot index (`0` or `1`).
        pseudo (str): Player username assigned to this slot.
        player_class (str): Character class name played in this slot.
        connected (bool): Whether the player's game WebSocket is currently connected.
        ws_url (str): Full WebSocket URL (`ws://` or `wss://`) for this slot.
    """
    player_index: int
    pseudo: str
    player_class: str
    connected: bool
    ws_url: str


class RoomResponse(BaseModel):
    """
    Serialized REST representation of an active `GameRoom`.

    Attributes:
        room_id (str): Unique identifier of the room.
        launch_mode (LaunchMode): Mode used to start the session (`newGame` or `load`).
        difficulty (DifficultyMode): Active difficulty or custom map mode.
        current_state (str): Class name of the current `ocd_lib` game state.
        slots (list[PlayerSlotInfo]): Ordered list of player slots in the room.
    """
    room_id: str
    launch_mode: LaunchMode
    difficulty: DifficultyMode
    current_state: str
    slots: list[PlayerSlotInfo]


router = APIRouter(prefix="/api/rooms", tags=["Rooms"])


@router.get("/options", summary="Liste dynamiquement les classes de ocd_lib et les difficultés")
async def get_game_options():
    """
    Return playable character classes exposed by `ocd_lib` and supported difficulty modes.

    Returns:
        dict[str, list[str]]: Available `"classes"` and `"difficulties"` values.
    """
    return {
        "classes": LobbyManager.available_classes(),
        "difficulties": [d.value for d in DifficultyMode],
    }

def _require_jwt(authorization: str | None = Header(default=None)) -> str:
    """Vérifie l'en-tête Authorization: Bearer <token> et retourne le `sub` du JWT."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token d'authentification manquant.",
        )

    token = authorization.removeprefix("Bearer ").strip()
    secret_key = os.getenv("AUTH_SECRET_KEY")
    if not secret_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Configuration serveur incomplète (AUTH_SECRET_KEY).",
        )

    try:
        payload = jwt.decode(
            token,
            secret_key,
            algorithms=[_JWT_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide ou expiré.",
        )

    return str(payload["sub"])

@router.post("/", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
async def create_room(payload: CreateRoomRequest, request: Request, _subject: str = Depends(_require_jwt)):
    """
    Create a `GameRoom` from a lobby party and broadcast `GAME_READY` to all party members.

    Args:
        payload (CreateRoomRequest): Party ID and requesting leader's username.
        request (Request): Incoming FastAPI HTTP request providing app state and host info.

    Returns:
        RoomResponse: Created room metadata and WebSocket slot URLs.

    Raises:
        HTTPException: `404` if the party does not exist, `403` if the requester is not the party
            leader, or `400` if room initialization fails validation.
    """
    lobby_manager = request.app.state.lobby_manager
    room_manager = request.app.state.room_manager

    party = lobby_manager.get_party(payload.party_id)
    if not party:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Équipe introuvable.")

    if payload.requester_pseudo != party.leader:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Seul le chef d'équipe ({party.leader}) peut lancer la partie.",
        )

    try:
        room = room_manager.create_room(party=party)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    for idx, member_pseudo in enumerate(room.player_pseudos):
        await lobby_manager.notify_player(member_pseudo, {
            "type": "GAME_READY",
            "mode": "SOLO" if len(room.player_pseudos) == 1 else "COOP",
            "room_id": room.room_id,
            "player_index": idx,
            "ws_url": f"/ws/game/{room.room_id}/{idx}",
            # Partie chargée : les joueurs construisent leur plateau depuis la même sauvegarde.
            "save_data": party.save_data if party.launch_mode == LaunchMode.LOAD else None,
            "custom_map_data": (
                party.custom_map_data
                if party.launch_mode == LaunchMode.NEW_GAME
                and party.difficulty == DifficultyMode.PERSONALIZED
                else None
            ),
        })
    # La configuration est finie : au retour au menu, l'invité ne doit pas y être renvoyé.
    party.in_setup = False
    # La sauvegarde est utilisée : elle ne doit pas resservir au prochain chargement,
    # qui doit attendre la nouvelle version envoyée par le chef.
    party.save_id = None
    party.save_data = None
    await lobby_manager.broadcast_party(party)

    return _build_room_response(room, request)


@router.get("/", response_model=list[RoomResponse])
async def list_rooms(request: Request):
    """
    List all currently active game rooms on the server.

    Args:
        request (Request): Incoming FastAPI HTTP request.

    Returns:
        list[RoomResponse]: Serialized list of active rooms.
    """
    return [_build_room_response(r, request) for r in request.app.state.room_manager.list_rooms()]


@router.get("/{room_id}", response_model=RoomResponse)
async def get_room(room_id: str, request: Request):
    """
    Retrieve details for a specific active game room.

    Args:
        room_id (str): Unique identifier of the room.
        request (Request): Incoming FastAPI HTTP request.

    Returns:
        RoomResponse: Serialized room state and player slot info.

    Raises:
        HTTPException: `404` if no room exists with `room_id`.
    """
    room = request.app.state.room_manager.get_room(room_id)
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salle introuvable.")
    return _build_room_response(room, request)


def _build_room_response(room: GameRoom, request: Request) -> RoomResponse:
    """
    Convert an internal `GameRoom` instance into a `RoomResponse` Pydantic schema.

    Args:
        room (GameRoom): Active server game room.
        request (Request): HTTP request used to derive the WebSocket scheme and host.

    Returns:
        RoomResponse: Formatted API response with per-player WebSocket URLs.
    """
    host = request.url.netloc or "localhost:8000"
    ws_scheme = "wss" if request.url.scheme == "https" else "ws"
    

    slots = [
        PlayerSlotInfo(
            player_index=idx,
            pseudo=room.player_pseudos[idx],
            player_class=room.player_classes[idx],
            connected=(idx in room.sids),
            ws_url=f"{ws_scheme}://{host}/ws/game/{room.room_id}/{idx}",
        )
        for idx in range(len(room.player_pseudos))
    ]

    return RoomResponse(
        room_id=room.room_id,
        launch_mode=room.launch_mode,
        difficulty=room.difficulty,
        current_state=type(room.game_manager.state).__name__,
        slots=slots,
    )
