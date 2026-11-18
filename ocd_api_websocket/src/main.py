from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ocd_api_websocket.rest.rooms import router as rooms_router
from ocd_api_websocket.ws.game_ws import router as game_ws_router
from ocd_api_websocket.ws.lobby_ws import router as lobby_ws_router
from ocd_api_websocket.realtime.lobby_manager import LobbyManager
from ocd_api_websocket.realtime.RoomManager import RoomManager


def create_app() -> FastAPI:
    application = FastAPI(
        title="One Card Dungeon - Multiplayer API",
        version="0.1.0",
        description="Serveur temps réel FastAPI propulsé par ocd_lib",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Initialisation des gestionnaires centraux en mémoire
    application.state.lobby_manager = LobbyManager()
    application.state.room_manager = RoomManager()

    # Enregistrement des routes REST et WebSockets
    application.include_router(rooms_router)
    application.include_router(lobby_ws_router)
    application.include_router(game_ws_router)

    @application.get("/health", tags=["System"])
    async def health_check():
        return {"status": "ok"}

    return application


app = create_app()