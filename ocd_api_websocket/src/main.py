from fastapi import FastAPI
from ocd_api_websocket.realtime.lobby_manager import LobbyManager
from ocd_api_websocket.realtime.RoomManager import RoomManager
from ocd_api_websocket.realtime.sio_server import raw_sio, register_sio_handlers
from ocd_api_websocket.rest.rooms import router as rooms_router
from socketio.asgi import ASGIApp


def create_app() -> FastAPI:
    application = FastAPI(
        title="One Card Dungeon - Multiplayer API",
        version="0.1.0",
        description="Serveur temps réel FastAPI + Socket.IO propulsé par ocd_lib",
    )

    # Initialisation des gestionnaires centraux en mémoire
    application.state.lobby_manager = LobbyManager()
    application.state.room_manager = RoomManager()

    # Enregistrement des routes REST
    application.include_router(rooms_router)

    @application.get("/health", tags=["System"])
    async def health_check():
        return {"status": "ok"}

    return application


fastapi_app = create_app()
register_sio_handlers(fastapi_app.state)

app = ASGIApp(raw_sio, other_asgi_app=fastapi_app)