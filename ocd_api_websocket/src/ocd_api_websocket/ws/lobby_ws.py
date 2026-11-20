"""WebSocket endpoint handling lobby presence, co-op invites, and pre-game party setup."""


from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from ocd_api_websocket.realtime.lobby_manager import LobbyManager

router = APIRouter(tags=["Lobby"])


@router.websocket("/ws/lobby/{pseudo}")
async def lobby_websocket(websocket: WebSocket, pseudo: str):
    """
    Manage a player's persistent lobby WebSocket session.

    Upon connection, creates an initial solo party and sends a `PARTY_UPDATED` event.
    Processes incoming JSON commands (`SEND_INVITE`, `ACCEPT_INVITE`, `DECLINE_INVITE`,
    `SET_LAUNCH_MODE`, `SELECT_CLASS`, `SET_DIFFICULTY`, `SEARCH_PLAYERS`) and cleans up
    player presence and party state on disconnect.

    Args:
        websocket (WebSocket): Incoming FastAPI WebSocket connection.
        pseudo (str): Username identifying the connected player.
    """
    lobby_manager: LobbyManager = websocket.app.state.lobby_manager

    # 1. Connexion au lobby et création de l'équipe solo initiale
    party = await lobby_manager.connect(pseudo, websocket)
    await websocket.send_json({
        "type": "PARTY_UPDATED",
        "party": party.to_dict(),
    })

    try:
        while True:
            data = await websocket.receive_json()
            msg_type : str = data.get("type")

            try:
                match msg_type:
                # --- A. INVITATIONS D'ÉQUIPE ---
                    case "SEND_INVITE":
                        invite = await lobby_manager.send_invite(
                            sender=pseudo,
                            receiver=data["to"],
                        )
                        await websocket.send_json({
                            "type": "INVITE_SENT",
                            "invite_id": invite.invite_id,
                            "to": invite.receiver,
                        })

                    case "ACCEPT_INVITE":
                        await lobby_manager.accept_invite(
                            invite_id=data["invite_id"],
                            receiver=pseudo,
                        )

                    case "DECLINE_INVITE":
                        await lobby_manager.decline_invite(
                            invite_id=data["invite_id"],
                            receiver=pseudo,
                        )

                    # --- B. MODE DE LANCEMENT (Chef uniquement : "newGame" vs "load") ---
                    case "SET_LAUNCH_MODE":
                        await lobby_manager.set_launch_mode(
                            pseudo=pseudo,
                            launch_mode=data["launch_mode"],
                            save_id=data.get("save_id"),
                            save_data=data.get("save_data"),
                        )

                    # --- C. CONFIGURATION COLLABORATIVE (En mode "newGame") ---
                    case "SELECT_CLASS":
                        await lobby_manager.select_class(
                            pseudo=pseudo,
                            player_class=data["player_class"],
                        )

                    case "SET_DIFFICULTY":
                        await lobby_manager.set_difficulty(
                            pseudo=pseudo,
                            difficulty=data["difficulty"],
                            custom_map_data=data.get("custom_map_data"),
                        )

                    # --- D. RECHERCHE DE JOUEURS EN LIGNE (IPartyService.search) ---
                    case "SEARCH_PLAYERS":
                        results = lobby_manager.search_online(
                            text=data.get("text", ""),
                            exclude=pseudo,
                        )
                        await websocket.send_json({
                            "type": "SEARCH_RESULTS",
                            "players": results,
                        })

                    case _:
                        await websocket.send_json({
                            "type": "ERROR",
                            "message": f"Type de message lobby inconnu : '{msg_type}'",
                        })

            except KeyError as e:
                await websocket.send_json({
                    "type": "ERROR",
                    "message": f"Champ obligatoire manquant : {e.args[0]}",
                })
            except ValueError as e:
                await websocket.send_json({
                    "type": "ERROR",
                    "message": str(e),
                })

    except WebSocketDisconnect:
        await lobby_manager.disconnect(pseudo)