"""Socket.IO server handling lobby presence, party setup, and real-time gameplay."""

import asyncio
import json
import logging
import os
from collections.abc import Callable
from ctypes import ArgumentError
from typing import Any, Protocol, cast

import jwt
from ocd_api_websocket.realtime.ActionFactory import ActionFactory
from ocd_api_websocket.realtime.GameRoom import GameRoom
from ocd_api_websocket.realtime.lobby_manager import EmitFn, LobbyManager
from ocd_api_websocket.realtime.RoomManager import RoomManager
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from ocd_lib.state.StateWin import StateWin
from socketio.async_server import AsyncServer


class _SocketIOServerProtocol(Protocol):
    def on(
        self,
        event: str,
        handler: Callable[..., Any] | None = None,
        namespace: str | None = None,
    ) -> Any: ...

    async def emit(
        self,
        event: str,
        data: Any = None,
        to: str | None = None,
        room: str | None = None,
        skip_sid: str | list[str] | None = None,
        namespace: str | None = None,
        callback: Callable[..., Any] | None = None,
        ignore_queue: bool = False,
    ) -> None: ...

    async def save_session(
        self,
        sid: str,
        session: dict[str, Any],
        namespace: str | None = None,
    ) -> None: ...

    async def get_session(
        self,
        sid: str,
        namespace: str | None = None,
    ) -> dict[str, Any] | None: ...


raw_sio = AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*",
)
sio: _SocketIOServerProtocol = cast(_SocketIOServerProtocol, raw_sio)


def _next_alive_player_index(players: list[AbcPlayer], start_index: int) -> int | None:
    for idx in range(start_index, len(players)):
        if players[idx].hp > 0:
            return idx
    return None


# What a dead player (a spectator until the next level) can still do: save, choose its reward,
# and start the game again once it is over.
_DEAD_PLAYER_ACTIONS = ("SAVE_GAME", "REWARD_HP", "REWARD_STAT", "RESTART")


def _start_next_level_once_rewarded(room: GameRoom, num_players: int) -> None:
    """In StateEndLvl, start the next level once every player has chosen its reward."""
    gm = room.game_manager
    if not isinstance(gm.state, StateEndLvl) or not set(range(num_players)).issubset(room.rewarded_players):
        return
    room.active_player_index = 0
    room.rolled_players.clear()
    room.assigned_players.clear()
    room.rewarded_players.clear()
    gm.next()


_JWT_ALGORITHM = "HS256"

# Shown in the logs of the server: uvicorn prints this logger at the INFO level.
logger = logging.getLogger("uvicorn.error")

# How long a game waits for a player whose connection was cut (network, proxy) to come back,
# before it ends for the other player. A player who leaves on purpose sends LEAVE: no wait.
RECONNECT_GRACE_SECONDS = 30.0


async def _end_game(room_manager: RoomManager, room: GameRoom, pseudo: str, why: str) -> None:
    """End a game for everyone: the room is removed and the players still connected go to the menu."""
    if room_manager.get_room(room.room_id) is not room:
        return  # already ended
    room_manager.remove_room(room.room_id)
    for task in room.end_tasks.values():
        task.cancel()
    room.end_tasks.clear()
    logger.info("game %s ended: %s %s", room.room_id, pseudo, why)
    await room.broadcast({"type": "GAME_ENDED", "pseudo": pseudo})


async def _end_if_not_back(room_manager: RoomManager, room: GameRoom, player_index: int) -> None:
    """End the game if the player whose connection was cut has not come back in time."""
    await asyncio.sleep(RECONNECT_GRACE_SECONDS)
    room.end_tasks.pop(player_index, None)
    if player_index in room.sids:
        return  # came back
    await _end_game(room_manager, room, room.player_pseudos[player_index], "did not come back")


def _game_ready(room: GameRoom, player_index: int, save_data: dict[str, Any] | None) -> dict[str, Any]:
    """
    The GAME_READY message of a player: the game to join, and its board when it is not a new one.

    Args:
        room (GameRoom): The game.
        player_index (int): The index of the player in the game.
        save_data (dict[str, Any] | None): The board of the game, None for a new game.

    Returns:
        dict[str, Any]: The message.
    """
    return {
        "type": "GAME_READY",
        "mode": "SOLO" if len(room.player_pseudos) == 1 else "COOP",
        "room_id": room.room_id,
        "player_index": player_index,
        "ws_url": f"/ws/game/{room.room_id}/{player_index}",
        "save_data": save_data,
    }


def _verify_jwt_token(token: str) -> str | None:
    """Décode et valide le JWT émis par api-rest. Retourne le `sub` ou None."""
    secret_key = os.getenv("AUTH_SECRET_KEY")
    if not secret_key:
        return None
    try:
        payload = jwt.decode(
            token,
            secret_key,
            algorithms=[_JWT_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        return str(payload["sub"])
    except jwt.InvalidTokenError:
        return None


async def _send_turn_save(room: GameRoom) -> None:
    """
    Between two turns, send the game to player 1 (`TURN_STARTED`).

    Player 1 keeps it as the crash copy of the game (autosave), left if a player crashes. It is
    sent once the monsters have played (`StateMonster`, the game waits for Roll Dice) and before
    the dice are rolled (`StateRollDice`) for a game which starts, is loaded or enters a new
    level: a saved game starts again before the dice. The Roll Dice that follows the monsters on
    the same map is the same turn, already sent: sending it again was a second write to the API
    at each turn. Nothing is sent once every player is dead.
    """
    gm = room.game_manager
    if not isinstance(gm.state, (StateMonster, StateRollDice)) or gm.state is room.turn_state:
        return
    if not any(player.hp > 0 for player in gm.board.players):
        return
    same_turn = (
        isinstance(gm.state, StateRollDice)
        and isinstance(room.turn_state, StateMonster)
        and gm.board.current_map is room.turn_map
    )
    room.turn_state = gm.state
    room.turn_map = gm.board.current_map
    if same_turn:
        return
    await room.send_to_player(0, {"type": "TURN_STARTED", "save_data": json.loads(gm.serialise())})


def register_sio_handlers(app_state: Any) -> None:
    lobby_manager: LobbyManager = app_state.lobby_manager
    room_manager: RoomManager = app_state.room_manager

    async def emit_to_sid(sid: str, payload: dict[str, Any]) -> None:
        await sio.emit("server_message", payload, to=sid)

    lobby_manager.set_emitter(emit_to_sid)

    async def connect(sid: str, environ: dict[str, Any], auth: dict[str, Any] | None) -> bool:
        if not auth or "channel" not in auth:
            return False

        token_raw = auth.get("token")
        if not token_raw:
            return False

        subject = _verify_jwt_token(str(token_raw))
        if not subject:
            return False

        channel = str(auth["channel"])

        if channel == "lobby":
            pseudo_raw = auth.get("pseudo")
            if not pseudo_raw:
                return False
            pseudo = str(pseudo_raw)
            party = await lobby_manager.connect(pseudo, sid)
            await sio.save_session(sid, {"channel": "lobby", "pseudo": pseudo, "user_id": subject})
            playing = room_manager.find_room_of(pseudo)
            if playing is None:
                await emit_to_sid(sid, {
                    "type": "PARTY_UPDATED",
                    "party": party.to_dict(),
                })
                return True
            # Back after a crash, while the game still waits: the party is made again and the
            # player is sent back into the game, from where it is.
            room, player_index = playing
            await lobby_manager.restore_party(room.player_pseudos, room.player_classes)
            logger.info("game %s: %s (player %d) sent back into the game", room.room_id, pseudo, player_index + 1)
            await emit_to_sid(sid, _game_ready(room, player_index, json.loads(room.game_manager.serialise())))
            return True

        if channel == "game":
            room_id_raw = auth.get("room_id")
            if room_id_raw is None or "player_index" not in auth:
                return False

            room_id = str(room_id_raw)
            player_index = int(auth["player_index"])
            room = room_manager.get_room(room_id)
            if not room:
                return False

            gm = room.game_manager
            if gm.board.current_map is None or player_index < 0 or player_index >= len(gm.board.current_map.players):
                return False

            room.set_emitter(emit_to_sid)
            returning = room.end_tasks.pop(player_index, None)
            if returning is not None:
                returning.cancel()  # back in time: the game goes on
            room.sids[player_index] = sid
            logger.info(
                "game %s: %s (player %d) %s",
                room_id, room.player_pseudos[player_index], player_index + 1,
                "reconnected" if returning is not None else "connected",
            )
            await sio.save_session(sid, {
                "channel": "game",
                "room_id": room_id,
                "player_index": player_index,
                "user_id": subject,
            })

            async with room.lock:
                full_snapshot = room.serializer.build_full_snapshot(gm, room)
                await emit_to_sid(sid, {
                    "type": "FULL_STATE",
                    "room_id": room.room_id,
                    "player_pseudos": room.player_pseudos,
                    "state": full_snapshot,
                })
                if player_index == 0:
                    room.turn_state = None
                    await _send_turn_save(room)
            return True

        return False

    async def disconnect(sid: str, reason: Any = None) -> None:
        session = await sio.get_session(sid)
        if not session:
            await lobby_manager.disconnect_by_sid(sid)
            return

        if session.get("channel") == "lobby":
            await lobby_manager.disconnect_by_sid(sid)
        elif session.get("channel") == "game":
            room_id = str(session["room_id"])
            player_index = int(session["player_index"])
            room = room_manager.get_room(room_id)
            if room and room.sids.get(player_index) == sid:
                # Connection cut (network, proxy): the game waits for the player to come back. A
                # player who leaves on purpose has sent LEAVE first: the game is already ended.
                room.sids.pop(player_index, None)
                logger.info(
                    "game %s: %s (player %d) disconnected (%s), waiting %.0fs for them",
                    room_id, room.player_pseudos[player_index], player_index + 1, reason,
                    RECONNECT_GRACE_SECONDS,
                )
                room.end_tasks[player_index] = asyncio.create_task(
                    _end_if_not_back(room_manager, room, player_index)
                )

    async def on_client_message(sid: str, data: dict[str, Any]) -> None:
        session = await sio.get_session(sid)
        if not session:
            return

        if session.get("channel") == "lobby":
            await _handle_lobby_message(
                sid=sid,
                pseudo=str(session["pseudo"]),
                data=data,
                lobby_manager=lobby_manager,
                emit_to_sid=emit_to_sid,
            )
        elif session.get("channel") == "game":
            await _handle_game_message(
                sid=sid,
                room_id=str(session["room_id"]),
                player_index=int(session["player_index"]),
                data=data,
                room_manager=room_manager,
                emit_to_sid=emit_to_sid,
            )

    sio.on("connect", connect)
    sio.on("disconnect", disconnect)
    sio.on("client_message", on_client_message)


async def _handle_lobby_message(
    sid: str,
    pseudo: str,
    data: dict[str, Any],
    lobby_manager: LobbyManager,
    emit_to_sid: EmitFn,
) -> None:
    msg_type: str | None = data.get("type")

    try:
        match msg_type:
            case "SEND_INVITE":
                invite = await lobby_manager.send_invite(
                    sender=pseudo,
                    receiver=data["to"],
                )
                await emit_to_sid(sid, {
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

            case "LEAVE_PARTY":
                await lobby_manager.leave_party(pseudo)

            case "SET_LAUNCH_MODE":
                await lobby_manager.set_launch_mode(
                    pseudo=pseudo,
                    launch_mode=data["launch_mode"],
                    save_id=data.get("save_id"),
                    save_data=data.get("save_data"),
                )

            case "SELECT_CLASS":
                await lobby_manager.select_class(
                    pseudo=pseudo,
                    player_class=data["player_class"],
                )

            case "SET_DIFFICULTY":
                # TODO: only the leader of the party may change the difficulty. The app already hides
                #  it from the guest, but the server must refuse the message too (check the leader
                #  in lobby_manager.set_difficulty, and answer with an ERROR).
                await lobby_manager.set_difficulty(
                    pseudo=pseudo,
                    difficulty=data["difficulty"],
                    custom_map_data=data.get("custom_map_data"),
                )

            case "SEARCH_PLAYERS":
                results = lobby_manager.search_online(
                    text=data.get("text", ""),
                    exclude=pseudo,
                )
                await emit_to_sid(sid, {
                    "type": "SEARCH_RESULTS",
                    "players": results,
                })

            case _:
                await emit_to_sid(sid, {
                    "type": "ERROR",
                    "message": f"Type de message lobby inconnu : '{msg_type}'",
                })

    except KeyError as e:
        await emit_to_sid(sid, {
            "type": "ERROR",
            "message": f"Champ obligatoire manquant : {e.args[0]}",
        })
    except ValueError as e:
        await emit_to_sid(sid, {
            "type": "ERROR",
            "message": str(e),
        })


async def _handle_game_message(
    sid: str,
    room_id: str,
    player_index: int,
    data: dict[str, Any],
    room_manager: RoomManager,
    emit_to_sid: EmitFn,
) -> None:
    
    room = room_manager.get_room(room_id)
    if not room:
        await emit_to_sid(sid, {"type": "ERROR", "message": f"Salle '{room_id}' introuvable."})
        return

    gm = room.game_manager
    if gm.board.current_map is None:
        return

    action_type = data.get("action")
    if action_type == "LEAVE":  # left on purpose: the other player goes to the menu at once
        await _end_game(room_manager, room, room.player_pseudos[player_index], "left the game")
        return

    players = gm.board.current_map.players
    num_players = len(players)
    if not 0 <= player_index < num_players:
        return

    async with room.lock:
        # A dead player watches the other one until the next level, where the heal brings it back.
        if players[player_index].hp <= 0 and action_type not in _DEAD_PLAYER_ACTIONS:
            return
        try:
            # 1. Sauvegarde : seul le joueur 1 (le chef, qui a lancé la partie) sauvegarde,
            # au même format qu'en solo ; l'API connaît déjà les joueurs de la sauvegarde.
            if action_type == "SAVE_GAME":
                if player_index != 0:
                    await emit_to_sid(sid, {
                        "type": "ERROR",
                        "message": "Seul le joueur 1 peut sauvegarder la partie.",
                    })
                    return
                await emit_to_sid(sid, {
                    "type": "GAME_SAVED",
                    "save_data": json.loads(gm.serialise()),
                })
                return

            # Fin de partie : seul le joueur 1 choisit de rejouer (ou de quitter, en se déconnectant)
            if action_type == "RESTART":
                if player_index != 0:
                    await emit_to_sid(sid, {
                        "type": "ERROR",
                        "message": "Seul le joueur 1 peut relancer la partie.",
                    })
                    return
                if not isinstance(gm.state, (StateGameOver, StateWin)):
                    return
                room.restart()
                gm = room.game_manager
                await room.broadcast({
                    "type": "FULL_STATE",
                    "room_id": room.room_id,
                    "player_pseudos": room.player_pseudos,
                    "state": room.serializer.build_full_snapshot(gm, room),
                })
                await _send_turn_save(room)
                return

            # 2. Phase de dés
            if action_type == "ROLL_DICE":
                if player_index in room.rolled_players:
                    return
                action = ActionFactory.build_action(player_index, data)
                gm.execute(action)
                room.rolled_players.add(player_index)
                alive_indices = {i for i, p in enumerate(gm.board.current_map.players) if p.hp > 0}
                if alive_indices.issubset(room.rolled_players) and isinstance(gm.state, StateRollDice):
                    gm.next()

            elif action_type == "ASSIGN_DICE":
                if player_index in room.assigned_players:
                    return
                action = ActionFactory.build_action(player_index, data)
                gm.execute(action)
                room.assigned_players.add(player_index)
                alive_indices = {i for i, p in enumerate(gm.board.current_map.players) if p.hp > 0}
                if alive_indices.issubset(room.assigned_players) and isinstance(gm.state, StateAssignDice):
                    first_alive = _next_alive_player_index(gm.board.current_map.players, 0)
                    room.active_player_index = first_alive if first_alive is not None else 0
                    gm.next()

            elif action_type == "SKILL":
                if player_index in room.assigned_players:
                    return
                gm.execute(ActionFactory.build_skill(player_index, players[player_index], data))

            # Reverse action(s)
            elif action_type == "REVERSE":
                number = data.get("number",-1)
                if isinstance(gm.state, StatePlayer) and player_index != room.active_player_index:
                    await room.send_to_player(player_index, {
                        "type": "ERROR",
                        "message": "Ce n'est pas votre tour.",
                    })
                    return
                if not gm.can_reverse(player_index, number):
                    await room.send_to_player(player_index, {
                        "type": "ERROR",
                        "message": "Vous ne pouvez pas annuler une action d'un autre joueur",
                    })
                    return
                gm.reverse(number)

            # 3. Fin de phase / tour
            elif action_type == "NEXT_PHASE":
                if isinstance(gm.state, (StateRollDice, StateAssignDice)):
                    return

                if isinstance(gm.state, StatePlayer):
                    if player_index != room.active_player_index:
                        await room.send_to_player(player_index, {
                            "type": "ERROR",
                            "message": "Ce n'est pas votre tour.",
                        })
                        return

                    # The last monster killed: the other players have nothing left to do, the level
                    # ends with this turn (StatePlayer.next goes to StateEndLvl or StateWin).
                    monsters_left = any(m.hp > 0 for m in gm.board.current_map.monsters)
                    next_alive = _next_alive_player_index(
                        gm.board.current_map.players, room.active_player_index + 1
                    ) if monsters_left else None
                    if next_alive is not None:
                        room.active_player_index = next_alive
                    else:
                        room.active_player_index = 0
                        room.rolled_players.clear()
                        room.assigned_players.clear()
                        gm.next()
                elif isinstance(gm.state, StateEndLvl):
                    _start_next_level_once_rewarded(room, num_players)
                else:
                    gm.next()

            # 4. Récompenses de fin de niveau : le niveau suivant commence quand tous ont choisi
            elif action_type in ("REWARD_HP", "REWARD_STAT"):
                if player_index in room.rewarded_players:
                    return
                if action_type == "REWARD_STAT" and players[player_index].hp <= 0:
                    await room.send_to_player(player_index, {
                        "type": "ERROR",
                        "message": "Un joueur mort revient au niveau suivant avec le soin.",
                    })
                    return
                action = ActionFactory.build_action(player_index, data)
                gm.execute(action)
                room.rewarded_players.add(player_index)
                _start_next_level_once_rewarded(room, num_players)

            # 5. Actions sur le plateau
            else:
                if isinstance(gm.state, StatePlayer) and player_index != room.active_player_index:
                    await room.send_to_player(player_index, {
                        "type": "ERROR",
                        "message": "Ce n'est pas votre tour.",
                    })
                    return

                action = ActionFactory.build_action(player_index, data)
                gm.execute(action)

            # Les monstres ont tué tout le monde : deux spectateurs ne peuvent plus jouer, la partie
            # est perdue sans attendre une action (StateMonster.next -> StateGameOver).
            if isinstance(gm.state, StateMonster) and not any(p.hp > 0 for p in gm.board.players):
                gm.next()

            # 6. Diffusion du delta aux joueurs
            delta_payload = room.serializer.compute_delta(gm, room)
            await room.broadcast(delta_payload)
            await _send_turn_save(room)

        except (IActionError, ArgumentError, RuntimeError, ValueError) as e:
            await room.send_to_player(player_index, {
                "type": "ERROR",
                "error_code": type(e).__name__,
                "message": str(e),
            })
        except Exception as e:  # a bug: written in the logs instead of being lost, the game goes on
            logger.exception("game %s: action %s of player %d failed", room_id, data, player_index + 1)
            await room.send_to_player(player_index, {
                "type": "ERROR",
                "error_code": type(e).__name__,
                "message": "Erreur du serveur.",
            })