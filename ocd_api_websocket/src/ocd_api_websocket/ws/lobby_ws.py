from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ocd_api_websocket.realtime.lobby_manager import LobbyManager

router = APIRouter(tags=["Lobby"])


@router.websocket("/ws/lobby/{pseudo}")
async def lobby_websocket(websocket: WebSocket, pseudo: str):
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
            msg_type = data.get("type")

            try:
                # --- A. INVITATIONS D'ÉQUIPE ---
                if msg_type == "SEND_INVITE":
                    invite = await lobby_manager.send_invite(
                        sender=pseudo,
                        receiver=data["to"],
                    )
                    await websocket.send_json({
                        "type": "INVITE_SENT",
                        "invite_id": invite.invite_id,
                        "to": invite.receiver,
                    })

                elif msg_type == "ACCEPT_INVITE":
                    await lobby_manager.accept_invite(
                        invite_id=data["invite_id"],
                        receiver=pseudo,
                    )

                elif msg_type == "DECLINE_INVITE":
                    await lobby_manager.decline_invite(
                        invite_id=data["invite_id"],
                        receiver=pseudo,
                    )

                # --- B. MODE DE LANCEMENT (Chef uniquement : "newGame" vs "load") ---
                elif msg_type == "SET_LAUNCH_MODE":
                    await lobby_manager.set_launch_mode(
                        pseudo=pseudo,
                        launch_mode=data["launch_mode"],
                        save_id=data.get("save_id"),
                        save_data=data.get("save_data"),
                    )

                # --- C. CONFIGURATION COLLABORATIVE (En mode "newGame") ---
                elif msg_type == "SELECT_CLASS":
                    await lobby_manager.select_class(
                        pseudo=pseudo,
                        player_class=data["player_class"],
                    )

                elif msg_type == "SET_DIFFICULTY":
                    await lobby_manager.set_difficulty(
                        pseudo=pseudo,
                        difficulty=data["difficulty"],
                        custom_map_data=data.get("custom_map_data"),
                    )

                # --- D. RECHERCHE DE JOUEURS EN LIGNE (IPartyService.search) ---
                elif msg_type == "SEARCH_PLAYERS":
                    results = lobby_manager.search_online(
                        text=data.get("text", ""),
                        exclude=pseudo,
                    )
                    await websocket.send_json({
                        "type": "SEARCH_RESULTS",
                        "players": results,
                    })

                else:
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