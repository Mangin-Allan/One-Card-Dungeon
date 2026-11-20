"""WebSocket endpoint orchestrating real-time gameplay actions and state synchronization."""
import json
from ctypes import ArgumentError

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from ocd_api_websocket.realtime.ActionFactory import ActionFactory
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice

router = APIRouter(tags=["Game"])

def _next_alive_player_index(players: list[AbcPlayer], start_index: int) -> int | None:
    """
    Find the index of the next living player (`hp > 0`) starting from `start_index`.

    Args:
        players (list[AbcPlayer]): Ordered player entities on the current map.
        start_index (int): Inclusive index from which to begin searching.

    Returns:
        int | None: Index of the next alive player, or `None` if no subsequent player is alive.
    """    
    for idx in range(start_index, len(players)):
        if players[idx].hp > 0:
            return idx
    return None

@router.websocket("/ws/game/{room_id}/{player_index}")
async def game_websocket(websocket: WebSocket, room_id: str, player_index: int):
    """
    Manage a player's real-time game WebSocket session within an active `GameRoom`.

    Validates the room and player slot, sends an initial `FULL_STATE` snapshot on connect,
    and processes turn-synchronized actions (`SAVE_GAME`, `ROLL_DICE`, `ASSIGN_DICE`,
    `NEXT_PHASE`, `REWARD_HP`, `REWARD_STAT`, `MOVE`, `ATTACK`) under `room.lock`,
    broadcasting computed state deltas to all connected players.

    Args:
        websocket (WebSocket): Incoming FastAPI WebSocket connection.
        room_id (str): Identifier of the target game room.
        player_index (int): Zero-based player slot index (`0` or `1`).
    """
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

                    # 2. Phase de dés : tout le monde lance dans StateRollDice, puis assigne dans StateAssignDice
                    if action_type == "ROLL_DICE":
                        if player_index in room.rolled_players:
                            continue
                        action = ActionFactory.build_action(player_index, data)
                        gm.execute(action)
                        room.rolled_players.add(player_index)
                        alive_indices = {i for i, p in enumerate(gm.board.current_map.players) if p.hp > 0}
                        if alive_indices.issubset(room.rolled_players) and isinstance(gm.state, StateRollDice):
                            gm.next()

                    elif action_type == "ASSIGN_DICE":
                        if player_index in room.assigned_players:
                            continue
                        action = ActionFactory.build_action(player_index, data)
                        gm.execute(action)
                        room.assigned_players.add(player_index)
                        alive_indices = {i for i, p in enumerate(gm.board.current_map.players) if p.hp > 0}
                        if alive_indices.issubset(room.assigned_players) and isinstance(gm.state, StateAssignDice):
                            first_alive = _next_alive_player_index(gm.board.current_map.players, 0)
                            room.active_player_index = first_alive if first_alive is not None else 0
                            gm.next()

                    # 3. Fin de phase / tour
                    elif action_type == "NEXT_PHASE":
                        if isinstance(gm.state, (StateRollDice, StateAssignDice)):
                            continue

                        if isinstance(gm.state, StatePlayer):
                            if player_index != room.active_player_index:
                                await room.send_to_player(player_index, {
                                    "type": "ERROR",
                                    "message": "Ce n'est pas votre tour.",
                                })
                                continue

                            next_alive = _next_alive_player_index(
                                gm.board.current_map.players, room.active_player_index + 1
                            )
                            if next_alive is not None:
                                room.active_player_index = next_alive
                            else:
                                room.active_player_index = 0
                                room.rolled_players.clear()
                                room.assigned_players.clear()
                                gm.next()
                        elif isinstance(gm.state, StateEndLvl):
                            all_indices = set(range(num_players))
                            if all_indices.issubset(room.rewarded_players):
                                room.active_player_index = 0
                                room.rolled_players.clear()
                                room.assigned_players.clear()
                                room.rewarded_players.clear()
                                gm.next()
                        else:
                            gm.next()

                    # 4. Récompenses de fin de niveau (joueurs vivants et morts)
                    elif action_type in ("REWARD_HP", "REWARD_STAT"):
                        if player_index in room.rewarded_players:
                            continue
                        action = ActionFactory.build_action(player_index, data)
                        gm.execute(action)
                        room.rewarded_players.add(player_index)

                    # 5. Actions sur le plateau (MOVE, ATTACK, REWARD_*)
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