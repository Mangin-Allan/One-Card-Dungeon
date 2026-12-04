import json
import logging
import queue
import threading
from collections.abc import Callable
from typing import Any, cast

from ocd_app.services.Config import Config
from ocd_app.services.WebSocketBridge import WebSocketBridge
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IGameManagerService import IGameManagerService
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.interfaces.ISkillAction import ISkillAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Board import Board
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.state.AbcState import AbcState
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from ocd_lib.state.StateWin import StateWin

STATE_CLASS_MAP: dict[str, type[AbcState]] = {
    "StateRollDice": StateRollDice,
    "StateAssignDice": StateAssignDice,
    "StatePlayer": StatePlayer,
    "StateMonster": StateMonster,
    "StateEndLvl": StateEndLvl,
    "StateWin": StateWin,
    "StateGameOver": StateGameOver
}

# Shown in the terminal of the game (WARNING and above, without any logging configuration).
logger = logging.getLogger(__name__)

# About 40 s of reconnection (1 s, 2 s, 4 s, then 5 s between attempts): longer than the 30 s the
# server waits for a player whose connection was cut. After that, the game is over on the server.
_RECONNECTION_ATTEMPTS = 10


def _mirror_state(state_cls: type[AbcState]) -> AbcState:
    """
    The state the server is in, without entering it here: creating a state plays it on the board
    (StateMonster moves the monsters, StateEndLvl creates the next map...), which only the server
    does. The client board changes only with what the server sends.
    """
    state = state_cls.__new__(state_cls)
    state.past_actions = []
    return state


class RemoteGameManagerService(IGameManagerService):
    """
    Implémentation réseau de IGameManagerService synchronisée par deltas WebSocket.

    The server plays the game: the board here only shows the states it sends. The monsters are
    known by the key the server gives them (their place at the start of the level), so a dead
    monster removed by the server is the one removed here.
    """

    def __init__(
        self,
        room_id: str,
        player_index: int,
        initial_board: Board,
        ws_base: str = Config.GAME_SOCKET_URL,
        auth: IAuthService | None = None,
    ) -> None:
        self._room_id = room_id
        self._player_index = player_index
        self._board = initial_board
        self.turn_number = 1
        self._state: AbcState = _mirror_state(StateRollDice)
        self._last_save_data: dict[str, Any] | None = None
        self._past_actions: list[tuple[bool,int | None]] = []
        # The game at the start of the current turn, sent by the server to player 1 (autosave).
        self._turn_save: str | None = None
        self._ended = False
        self._left = False
        self._reconnecting = False
        # The states sent by the server, applied by the game loop (consume_dirty) and not by the
        # network thread: the board is only changed while the views are not drawing it.
        self._pending: queue.Queue[dict[str, Any]] = queue.Queue()
        self._save_event = threading.Event()
        self.dirty: bool = False
        self.synced: bool = False

        self._active_player_index: int = 0
        self._rolled_players: list[int] = []
        self._assigned_players: list[int] = []
        self._rewarded_players: list[int] = []
        # The pseudos of the players, sent by the server with the whole game (FULL_STATE).
        self._player_pseudos: list[str] = []
        # The monster of each key of the server, for the current map.
        self._monster_keys: dict[str, AbcEntity] = {}
        self._keyed_map: object | None = None
        # How many times the server started the game again: a new round creates the map again.
        self._round = 0
        # Set before the connection: the server sends the state as soon as it is connected.
        self._on_state_updated: Callable[[], None] | None = None

        self.bridge = WebSocketBridge(
            base_url=ws_base,
            auth={
                "channel": "game",
                "room_id": room_id,
                "player_index": player_index,
            },
            # The current access token of the session, renewed if the server refuses it.
            auth_service=IAuthService.instance() if auth is None else auth,
            on_message=self._on_server_message,
            # A cut connection (network, proxy) comes back by itself: the server keeps the game
            # for a while. Over for good (no reconnection left), the game is over.
            on_disconnect=self._on_connection_cut,
            on_connect=self._on_connection_back,
            on_closed=self._on_connection_closed,
            reconnection=True,
            reconnection_attempts=_RECONNECTION_ATTEMPTS,
        )
        self.bridge.start()

    @property
    def is_multiplayer(self) -> bool:
        return True

    @property
    def player_index(self) -> int:
        return self._player_index

    @property
    def player_pseudos(self) -> list[str]:
        return self._player_pseudos

    @property
    def active_player_index(self) -> int:
        return self._active_player_index

    @property
    def rolled_players(self) -> list[int]:
        return self._rolled_players

    @property
    def assigned_players(self) -> list[int]:
        return self._assigned_players

    @property
    def rewarded_players(self) -> list[int]:
        return self._rewarded_players

    def consume_dirty(self) -> bool:
        """Apply the states received from the server, then return True once if the game changed."""
        while not self._pending.empty():
            msg = self._pending.get_nowait()
            if msg["type"] == "FULL_STATE":
                self._apply_snapshot(msg["state"])
            elif msg["type"] == "TURN_STARTED":
                self._turn_save = json.dumps(msg["save_data"])
                self.dirty = True
            else:
                self._apply_delta(msg["changes"])
        if self.dirty:
            self.dirty = False
            return True
        return False

    def set_on_state_updated(self, callback: Callable[[], None] | None) -> None:
        self._on_state_updated = callback
        if callback is not None and self.synced:
            callback()

    def _notify_state_updated(self) -> None:
        if self._on_state_updated is not None:
            self._on_state_updated()

    def _on_server_message(self, msg: dict[str, Any]) -> None:
        msg_type = msg.get("type")

        if msg_type in ("FULL_STATE", "STATE_DELTA", "TURN_STARTED"):
            self._pending.put(msg)
            if msg_type == "FULL_STATE":
                raw_pseudos: Any = msg.get("player_pseudos")
                pseudos = cast(list[Any], raw_pseudos) if isinstance(raw_pseudos, list) else []
                self._player_pseudos = [str(pseudo) for pseudo in pseudos]
                self.synced = True  # the game screen can be shown: consume_dirty applies the state
            self._notify_state_updated()

        elif msg_type == "GAME_SAVED":
            self._last_save_data = msg["save_data"]
            self._save_event.set()

        elif msg_type == "GAME_ENDED":
            if not self._left:
                logger.warning("game %s ended by the server: %s left", self._room_id, msg.get("pseudo"))
            self._ended = True
            self._notify_state_updated()

        elif msg_type == "ERROR":
            logger.warning("game %s: the server refused an action: %s", self._room_id, msg.get("message"))

    @property
    def is_reconnecting(self) -> bool:
        """Whether the connection is cut and coming back: the game waits for it."""
        return self._reconnecting

    def _on_connection_cut(self) -> None:
        """The connection is cut (network, proxy): it comes back by itself, the game waits."""
        if self._left or self._ended:
            return
        self._reconnecting = True
        self._notify_state_updated()

    def _on_connection_back(self) -> None:
        """The connection is back: the server sends the whole game again (FULL_STATE)."""
        if not self._reconnecting:
            return
        logger.warning("game %s: connection back", self._room_id)
        self._reconnecting = False
        self._notify_state_updated()

    def _on_connection_closed(self) -> None:
        """The connection is over for good (no reconnection left, server stopped): the game is over."""
        if self._left:
            return
        self._reconnecting = False
        self._ended = True
        self._notify_state_updated()

    def _sync_board_level(self, level: int) -> None:
        if self._board.current_map_index == level and self._board.current_map is not None:
            return
        self._board.createMap(level)

    def _keyed_monsters(self) -> dict[str, AbcEntity]:
        """The monsters of the current map by key: their index when the map was created."""
        current_map = self._board.current_map
        if current_map is not self._keyed_map:
            self._keyed_map = current_map
            monsters = current_map.monsters if current_map is not None else []
            self._monster_keys = {str(idx): monster for idx, monster in enumerate(monsters)}
        return self._monster_keys

    def _match_monsters(self, keys: list[str]) -> None:
        """
        Give the monsters of the map the keys of the full state of the server (connection, new level),
        keeping the ones already known: a monster missing here is a copy of the monster of the grid.
        """
        current_map = self._board.current_map
        if current_map is None:
            return
        known = self._keyed_monsters()
        if list(known) == keys:
            return
        unknown = [m for m in current_map.monsters if all(m is not k for k in known.values())]
        matched: dict[str, AbcEntity] = {}
        for key in keys:
            monster = known.get(key) or (unknown.pop(0) if unknown else current_map.grid.monster.model_copy())
            matched[key] = monster
        current_map.monsters[:] = list(matched.values())
        self._monster_keys = matched

    def _apply_snapshot(self, state_data: dict[str, Any]) -> None:
        game_round = int(state_data.get("round", self._round))
        restarted = game_round != self._round
        if "level" in state_data:
            if restarted:  # the game started again: a new map, even on the same level
                self._board.createMap(int(state_data["level"]))
            else:
                self._sync_board_level(int(state_data["level"]))
        self._round = game_round
        self._match_monsters(list(state_data.get("monsters", {})))
        self._apply_delta(state_data)
        self.dirty = True

    def _apply_delta(self, changes: dict[str, Any]) -> None:
        if "level" in changes:
            self._sync_board_level(int(changes["level"]))
        if "turn_number" in changes:
            turn_number = changes["turn_number"]
            if not isinstance(turn_number, int) or isinstance(turn_number, bool) or turn_number < 1:
                raise ValueError("The server sent an invalid turn number.")
            self._board.set_turn_number(turn_number)

        if "turn_number" in changes:
            turn_number = changes["turn_number"]
            if not isinstance(turn_number, int) or isinstance(turn_number, bool) or turn_number < 1:
                raise ValueError("The server sent an invalid turn number.")
            self.turn_number = turn_number

        if "current_state" in changes:
            state_cls = STATE_CLASS_MAP.get(changes["current_state"])
            if state_cls:
                self._state = _mirror_state(state_cls)
                self._past_actions = []
        if "past_actions" in changes:
            for key, action in changes["past_actions"].items():
                if action["reversible"] == True:
                    parsed_action = (True, action["player"])
                else:
                    parsed_action = (False, None)

                index = int(key)
                if index < len(self._past_actions):
                    self._past_actions[index] = parsed_action
                elif index == len(self._past_actions):
                    self._past_actions.append(parsed_action)
                else:
                    raise ValueError(f"Unexpected action index in state delta: {index}")

        if "current_state" not in changes:
            for key in sorted(changes.get("removed_action", []), key=int, reverse=True):
                self._past_actions.pop(int(key))

        if "active_player_index" in changes:
            self._active_player_index = changes["active_player_index"]
        if "rolled_players" in changes:
            self._rolled_players = list(changes["rolled_players"])
        if "assigned_players" in changes:
            self._assigned_players = list(changes["assigned_players"])
        if "rewarded_players" in changes:
            self._rewarded_players = list(changes["rewarded_players"])

        current_map = self._board.current_map
        if not current_map:
            return
        monsters = self._keyed_monsters()
        for key in changes.get("removed_monsters", []):
            removed = monsters.pop(str(key), None)
            if removed is None:
                continue
            removed.hp = 0  # only the dead monsters are removed: the map doesn't show it any more
            # by identity: two monsters with the same fields are still two monsters
            current_map.monsters[:] = [m for m in current_map.monsters if m is not removed]
        self.dirty = True

        # Mise à jour incrémentale des joueurs
        for idx_str, fields in changes.get("players", {}).items():
            idx = int(idx_str)
            if idx < len(current_map.players):
                player = current_map.players[idx]
                for k, v in fields.items():
                    if k == "dices":
                        v = tuple(v)
                    if hasattr(player, k):
                        setattr(player, k, v)

        # Mise à jour incrémentale des monstres, par clé
        for key, fields in changes.get("monsters", {}).items():
            monster = monsters.get(str(key))
            if monster is None:
                continue
            for k, v in fields.items():
                if hasattr(monster, k):
                    setattr(monster, k, v)


    # --- Implémentation de IGameManagerService ---
    def next(self) -> None:
        self.bridge.send({"action": "NEXT_PHASE"})

    def execute(self, action: IAction) -> None:
        # TODO: faire un match case ?
        if isinstance(action, RollDiceAction):
            self.bridge.send({"action": "ROLL_DICE"})
        elif isinstance(action, AssignDiceAction):
            self.bridge.send({
                "action": "ASSIGN_DICE",
                "move_dice_index": action.move_dice_index,
                "attack_dice_index": action.attack_dice_index,
                "defense_dice_index": action.defense_dice_index,
            })
        elif isinstance(action, MoveAction):
            self.bridge.send({
                "action": "MOVE",
                "new_x": action.new_x,
                "new_y": action.new_y,
            })
        elif isinstance(action, AttackAction):
            self.bridge.send({
                "action": "ATTACK",
                "monster": action.monster,
            })
        elif isinstance(action, RangerAction):
            self.bridge.send({"action": "SKILL", "energy_dice_index": action.energy_dice_index})
        elif isinstance(action, ISkillAction):
            self.bridge.send({"action": "SKILL"})
        elif isinstance(action, RewardHpAction):
            self.bridge.send({"action": "REWARD_HP"})
        elif isinstance(action, RewardStatAction):
            self.bridge.send({
                "action": "REWARD_STAT",
                "range": action.range,
                "attack": action.attack,
                "defense": action.defense,
                "move": action.move,
            })

    def can_reverse(self, player: int, number: int = -1) -> bool:
        if number > len(self._past_actions) or len(self._past_actions) == 0:
            return False
        
        if number == -1:
            number = len(self._past_actions)

        for action in self._past_actions[:-number-1:-1]:
            if not action[0] or action[1] != player:
                return False
            
        return True

    def reverse(self, number: int = -1):
        self.bridge.send({
            "action": "REVERSE",
            "number": number
        })

    def board(self) -> Board:
        return self._board

    def state(self) -> AbcState:
        return self._state

    def serialise(self) -> str:
        """
        Ask the game server for the JSON of the game (the save goes to the API, like in solo).

        Raises:
            TimeoutError: If the server doesn't answer within 3 seconds.
        """
        self._save_event.clear()
        self.bridge.send({"action": "SAVE_GAME"})
        if not self._save_event.wait(timeout=3.0) or not self._last_save_data:
            raise TimeoutError("The game server didn't send the game to save")
        return json.dumps(self._last_save_data)

    def game_id(self) -> str:
        return self._room_id

    def turn_save(self) -> str | None:
        """The game at the start of the current turn, as the server sent it (player 1 only)."""
        return self._turn_save

    @property
    def has_ended(self) -> bool:
        return self._ended

    def restart(self) -> None:
        """Ask the server to start the game again (player 1): it sends the new game to both players."""
        self.bridge.send({"action": "RESTART"})

    @staticmethod
    def start_thread(job: Callable[[], None]) -> None:
        """
        Run a job in a new thread, which doesn't keep the application open (like AutoSave).

        Args:
            job (Callable[[], None]): The job.
        """
        threading.Thread(target=job, daemon=True).start()

    def leave(self) -> None:
        """
        Leave the game: LEAVE tells the server it is on purpose, so it sends the other player to
        the menu at once instead of waiting for a reconnection. Then the connection is closed.

        LEAVE is sent waiting for the server to get it: only queued, it was lost by the closing
        connection, and the server took the exit for a crash (30 s before ending the game).
        The wait is done in a thread: the game goes back to the menu at once, without freezing.
        """
        self._left = True

        def leave_now() -> None:
            self.bridge.send_and_wait({"action": "LEAVE"})
            self.bridge.close()

        self.start_thread(leave_now)
