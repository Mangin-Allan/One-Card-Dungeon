"""Server-side game room managing an active solo or multiplayer session and its WebSockets."""

import asyncio
import json
import os
import tempfile
from importlib.resources import files
from typing import Any

from ocd_api_websocket.realtime.lobby_manager import (
    DifficultyMode,
    EmitFn,
    LaunchMode,
    Party,
)
from ocd_api_websocket.realtime.StateSerializer import StateSerializer
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.board.Map import Map
from ocd_lib.state.AbcState import AbcState

DIFFICULTY_FILE_MAP: dict[DifficultyMode, str] = {
    DifficultyMode.EASY: "DifficultyMapEasy.json",
    DifficultyMode.MEDIUM: "DifficultyMapMedium.json",
    DifficultyMode.HARD: "DifficultyMapHard.json",
}


class GameRoom:
    """
    Represents an active solo or cooperative multiplayer game session hosted on the server.

    Encapsulates the authoritative `ocd_lib` `GameManager` instance, turn synchronization
    trackers, and connected player WebSockets protected by an asynchronous lock[cite: 25].

    Attributes:
        room_id (str): Unique identifier of the game room[cite: 25].
        launch_mode (LaunchMode): Whether the room was started as a new game or loaded from a save[cite: 25].
        difficulty (DifficultyMode): Selected difficulty or custom map mode[cite: 25].
        player_pseudos (list[str]): Ordered player usernames matching their slot indices (`0`, `1`)[cite: 25].
        player_classes (list[str]): Ordered character class names corresponding to each player slot[cite: 25].
        serializer (StateSerializer): Snapshot and delta state serializer for network broadcasts[cite: 25].
        game_manager (GameManager): Authoritative domain game engine instance[cite: 25].
        sockets (dict[int, WebSocket]): Active WebSocket connections indexed by `player_index`[cite: 25].
        lock (asyncio.Lock): Mutual exclusion lock serializing state mutations and broadcasts[cite: 25].
        active_player_index (int): Index of the player currently allowed to act in `StatePlayer`[cite: 25].
        rolled_players (set[int]): Indices of players who have rolled their dice this turn[cite: 25].
        assigned_players (set[int]): Indices of players who have assigned their dice this turn[cite: 25].
        rewarded_players (set[int]): Indices of players who have claimed end-of-level rewards[cite: 25].
        turn_state (AbcState | None): The state (`StateMonster` or `StateRollDice`) whose game was
            last sent to player 1 for its autosave (`TURN_STARTED`), `None` before the first one.
        end_tasks (dict[int, asyncio.Task[None]]): For each player whose connection was cut, the
            task that ends the game if the player doesn't come back in time.
        turn_map (Map | None): The map of `turn_state`: a Roll Dice on another map is a new level.
        round (int): How many times the game was started again (`restart`): the clients create
            their map again when it changes, even on the same level.
    """

    def __init__(self, room_id: str, party: Party) -> None:
        """
        Initialize a new `GameRoom` from a configured lobby `Party`[cite: 25].

        Args:
            room_id (str): Unique identifier assigned to the room[cite: 25].
            party (Party): Lobby party containing members, mode, difficulty, and classes or save data[cite: 25].

        Raises:
            ValueError: If required classes, custom map data, or save data are invalid or missing[cite: 25].
            RuntimeError: If loading a saved game fails to initialize the current map[cite: 25].
        """
        self.room_id = room_id
        self.launch_mode = party.launch_mode
        self.difficulty = party.difficulty
        self.player_pseudos = list(party.members)
        self.player_classes: list[str] = []
        self.serializer = StateSerializer()
        self._party = party
        self.round = 0
        self._init_game()

        # Réseau & Concurrence : player_index (0 ou 1) -> sid Socket.IO actif
        self.sids: dict[int, str] = {}
        self._emit: EmitFn | None = None
        self.lock = asyncio.Lock()

        self.active_player_index: int = 0
        self.rolled_players: set[int] = set()
        self.assigned_players: set[int] = set()
        self.rewarded_players: set[int] = set()
        self.turn_state: AbcState | None = None
        self.turn_map: Map | None = None
        self.end_tasks: dict[int, asyncio.Task[None]] = {}

    def set_emitter(self, emit_fn: EmitFn) -> None:
        self._emit = emit_fn

    def _init_game(self) -> None:
        """Create the game of the party: a new game, or the saved one."""
        if self._party.launch_mode == LaunchMode.LOAD:
            self._init_from_save(self._party)
        else:
            self._init_new_game(self._party)

    def restart(self) -> None:
        """
        Start the game again, after a victory or a defeat: a new game with the same classes and
        difficulty, or the same save again for a loaded game. The turn trackers start again too.
        """
        self._init_game()
        self.game_manager.board.reset_turn_number()
        self.serializer = StateSerializer()
        self.round += 1
        self.active_player_index = 0
        self.rolled_players.clear()
        self.assigned_players.clear()
        self.rewarded_players.clear()
        self.turn_state = None
        self.turn_map = None

    def _init_new_game(self, party: Party) -> None:
        """
        Instantiate a fresh `GameManager` using the party's chosen classes and map difficulty[cite: 25].

        Args:
            party (Party): Lobby party configured with `LaunchMode.NEW_GAME`[cite: 25].

        Raises:
            ValueError: If a member has not selected a class or if `PERSONALIZED` difficulty
                lacks `custom_map_data`[cite: 25].
        """
        ordered_classes: list[str] = []
        for member in party.members:
            chosen = party.selected_classes.get(member)
            if not chosen:
                raise ValueError(f"Le joueur '{member}' n'a pas sélectionné de classe.")
            ordered_classes.append(chosen)

        self.player_classes = ordered_classes
        players = [PlayerFactory.create_default(cls_name) for cls_name in ordered_classes]

        if party.difficulty == DifficultyMode.PERSONALIZED:
            if not party.custom_map_data:
                raise ValueError("Les données de carte personnalisée sont manquantes.")
            # GridLoader.load attend un chemin de fichier : on écrit un JSON temporaire
            map_path = self._write_temp_json(party.custom_map_data)
            try:
                self.game_manager = GameManager.new_game(map_path=map_path, players=players)
            finally:
                self._cleanup_temp_file(map_path)
        else:
            folder = "onePlayer" if len(players) == 1 else "twoPlayer"
            filename = DIFFICULTY_FILE_MAP[party.difficulty]
            map_path = str(
                files(f"ocd_lib.loaders.difficultyLevel.{folder}").joinpath(filename)
            )
            self.game_manager = GameManager.new_game(map_path=map_path, players=players)

    def _init_from_save(self, party: Party) -> None:
        """
        Restore a `GameManager` in memory from the serialized save payload stored in `party`[cite: 25].

        Args:
            party (Party): Lobby party configured with `LaunchMode.LOAD` and `save_data`[cite: 25].

        Raises:
            ValueError: If `save_data` is missing, the party leader was not part of the save,
                or the current party size does not match the saved player count[cite: 25].
            RuntimeError: If the restored board does not contain an active `current_map`[cite: 25].
        """
        if not party.save_data:
            raise ValueError("Les données de sauvegarde sont manquantes.")

        # 1. Vérifie que le chef d'équipe actuel faisait bien partie de la sauvegarde
        saved_pseudos = party.save_data.get("player_pseudos")
        if saved_pseudos and party.leader not in saved_pseudos:
            raise ValueError(
                f"Le chef '{party.leader}' ne faisait pas partie de cette sauvegarde."
            )

        # 2. Conversion en str JSON (en retirant d'éventuelles métadonnées réseau non attendues par BoardLoader)
        board_save_dict = {
            k: v for k, v in party.save_data.items() if k != "player_pseudos"
        }
        save_json_str = json.dumps(board_save_dict)

        # 3. Chargement direct en mémoire via GameManager.from_save
        self.game_manager = GameManager.from_save(save_json=save_json_str)

        # 4. Vérifie le nombre de joueurs et assigne le nouveau Joueur 2 au slot 1
        if self.game_manager.board.current_map is None:
            raise RuntimeError("La carte courante n'a pas été initialisée lors du chargement.")

        loaded_players = self.game_manager.board.current_map.players
        if len(loaded_players) != len(party.members):
            raise ValueError(
                f"Cette sauvegarde nécessite {len(loaded_players)} joueur(s), "
                f"mais votre équipe en compte {len(party.members)}."
            )

        self.player_classes = [type(p).__name__ for p in loaded_players]

    @staticmethod
    def _write_temp_json(data: dict[str, Any]) -> str:
        """
        Serialize a dictionary into a temporary UTF-8 JSON file on disk[cite: 25].

        Args:
            data (dict[str, Any]): JSON-serializable map data[cite: 25].

        Returns:
            str: Absolute filesystem path to the created temporary file[cite: 25].
        """
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as tmp:
            json.dump(data, tmp)
            return tmp.name

    @staticmethod
    def _cleanup_temp_file(path: str) -> None:
        """
        Delete a temporary file if it exists on disk[cite: 25].

        Args:
            path (str): Filesystem path to remove[cite: 25].
        """
        if os.path.exists(path):
            os.remove(path)

    def get_player_index_by_pseudo(self, pseudo: str) -> int | None:
        """
        Look up the slot index (`0` or `1`) associated with a player's username[cite: 25].

        Args:
            pseudo (str): Username to search for[cite: 25].

        Returns:
            int | None: Zero-based player index if found, otherwise `None`[cite: 25].
        """
        try:
            return self.player_pseudos.index(pseudo)
        except ValueError:
            return None

    async def broadcast(self, payload: dict[str, Any]) -> None:
        if not self._emit:
            return
        for sid in list(self.sids.values()):
            await self._emit(sid, payload)

    async def send_to_player(self, player_index: int, payload: dict[str, Any]) -> None:
        sid = self.sids.get(player_index)
        if sid and self._emit:
            await self._emit(sid, payload)