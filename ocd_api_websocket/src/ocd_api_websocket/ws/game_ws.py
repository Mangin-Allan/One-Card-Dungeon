from ctypes import ArgumentError
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ocd_api_websocket.realtime.ActionFactory import ActionFactory
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice

router = APIRouter(tags=["Game"])


@router.websocket("/ws/game/{room_id}/{player_index}")
async def game_websocket(websocket: WebSocket, room_id: str, player_index: int):
    room_manager = websocket.app.state.room_manager
    room = room_manager.get_room(room_id)

    if not room:
        await websocket.accept()
        await websocket.send_json({"type": "ERROR", "message": f"Salle '{room_id}' introuvable."})
        await websocket.close(code=4004)
        return

    gm = room.game_manager
    if gm.board.current_map is None or player_index < 0 or player_index >= len(gm.board.current_map.players):
        await websocket.accept()
        await websocket.send_json({"type": "ERROR", "message": "Index de joueur invalide."})
        await websocket.close(code=4003)
        return

    await websocket.accept()
    room.sockets[player_index] = websocket

    async with room.lock:
        full_snapshot = room.serializer.build_full_snapshot(gm, room)
        await websocket.send_json({
            "type": "FULL_STATE",
            "room_id": room.room_id,
            "player_pseudos": room.player_pseudos,
            "state": full_snapshot,
        })

    try:
        while True:
            data = await websocket.receive_json()
            action_type = data.get("action")
            num_players = len(gm.board.current_map.players)

            async with room.lock:
                try:
                    # 1. Sauvegarde
                    if action_type == "SAVE_GAME":
                        save_dict = json.loads(gm.serialise())
                        save_dict["player_pseudos"] = room.player_pseudos
                        await websocket.send_json({
                            "type": "GAME_SAVED",
                            "save_data": save_dict,
                        })
                        continue

                    # 2. Phase de dés simultanée (Roll & Assign sans bloquer le partenaire)
                    if action_type == "ROLL_DICE":
                        if player_index in room.rolled_players:
                            continue
                        action = ActionFactory.build_action(player_index, data)
                        gm.execute(action)
                        room.rolled_players.add(player_index)
                        # On fait avancer la state machine en StateAssignDice dès le 1er lancer
                        if isinstance(gm.state, StateRollDice):
                            gm.next()

                    elif action_type == "ASSIGN_DICE":
                        if player_index in room.assigned_players:
                            continue
                        action = ActionFactory.build_action(player_index, data)
                        gm.execute(action)
                        room.assigned_players.add(player_index)
                        # Dès que TOUS les joueurs ont assigné leurs dés, on passe à StatePlayer (Joueur 0)
                        if len(room.assigned_players) >= num_players:
                            room.active_player_index = 0
                            if isinstance(gm.state, StateAssignDice):
                                gm.next()

                    # 3. Fin de phase / tour
                    elif action_type == "NEXT_PHASE":
                        # Ignore un NEXT_PHASE envoyé automatiquement par un client pendant la phase de dés
                        if isinstance(gm.state, (StateRollDice, StateAssignDice)):
                            continue

                        if isinstance(gm.state, StatePlayer):
                            if player_index != room.active_player_index:
                                await room.send_to_player(player_index, {
                                    "type": "ERROR",
                                    "message": "Ce n'est pas votre tour.",
                                })
                                continue

                            # Si Joueur 0 finit son tour -> passe la main au Joueur 1
                            if room.active_player_index + 1 < num_players:
                                room.active_player_index += 1
                            else:
                                # Tous les joueurs ont joué -> tour du monstre
                                room.active_player_index = 0
                                room.rolled_players.clear()
                                room.assigned_players.clear()
                                gm.next()
                        else:
                            # StateMonster ou StateEndLvl
                            gm.next()

                    # 4. Actions sur le plateau (MOVE, ATTACK, REWARD_*)
                    else:
                        if isinstance(gm.state, StatePlayer) and player_index != room.active_player_index:
                            await room.send_to_player(player_index, {
                                "type": "ERROR",
                                "message": "Ce n'est pas votre tour.",
                            })
                            continue

                        action = ActionFactory.build_action(player_index, data)
                        gm.execute(action)

                    # 5. Diffusion du delta aux 2 joueurs
                    delta_payload = room.serializer.compute_delta(gm, room)
                    await room.broadcast(delta_payload)

                except (IActionError, ArgumentError, RuntimeError) as e:
                    await room.send_to_player(player_index, {
                        "type": "ERROR",
                        "error_code": type(e).__name__,
                        "message": str(e),
                    })

    except WebSocketDisconnect:
        room.sockets.pop(player_index, None)