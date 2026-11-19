from fastapi import APIRouter, HTTPException, Request, status
from ocd_api_websocket.realtime.GameRoom import GameRoom
from ocd_api_websocket.realtime.lobby_manager import (
    DifficultyMode,
    LaunchMode,
    LobbyManager,
)
from pydantic import BaseModel, Field


class CreateRoomRequest(BaseModel):
    party_id: str = Field(description="ID de l'équipe formée dans le lobby")
    requester_pseudo: str = Field(description="Pseudo du joueur qui lance la partie (doit être le chef)")


class PlayerSlotInfo(BaseModel):
    player_index: int
    pseudo: str
    player_class: str
    connected: bool
    ws_url: str


class RoomResponse(BaseModel):
    room_id: str
    launch_mode: LaunchMode
    difficulty: DifficultyMode
    current_state: str
    slots: list[PlayerSlotInfo]


router = APIRouter(prefix="/api/rooms", tags=["Rooms"])


@router.get("/options", summary="Liste dynamiquement les classes de ocd_lib et les difficultés")
async def get_game_options():
    return {
        "classes": LobbyManager.available_classes(),
        "difficulties": [d.value for d in DifficultyMode],
    }


@router.post("/", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
async def create_room(payload: CreateRoomRequest, request: Request):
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
        })

    return _build_room_response(room, request)


@router.get("/", response_model=list[RoomResponse])
async def list_rooms(request: Request):
    return [_build_room_response(r, request) for r in request.app.state.room_manager.list_rooms()]


@router.get("/{room_id}", response_model=RoomResponse)
async def get_room(room_id: str, request: Request):
    room = request.app.state.room_manager.get_room(room_id)
    if not room:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Salle introuvable.")
    return _build_room_response(room, request)


def _build_room_response(room: GameRoom, request: Request) -> RoomResponse:
    host = request.url.netloc or "localhost:8000"
    ws_scheme = "wss" if request.url.scheme == "https" else "ws"

    slots = [
        PlayerSlotInfo(
            player_index=idx,
            pseudo=room.player_pseudos[idx],
            player_class=room.player_classes[idx],
            connected=(idx in room.sockets),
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