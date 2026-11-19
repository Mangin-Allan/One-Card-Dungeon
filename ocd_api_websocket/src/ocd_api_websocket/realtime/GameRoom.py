import asyncio
import json
import os
import tempfile
from importlib.resources import files
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect
from ocd_api_websocket.realtime.lobby_manager import DifficultyMode, LaunchMode, Party
from ocd_api_websocket.realtime.StateSerializer import StateSerializer
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.GameManager import GameManager

DIFFICULTY_FILE_MAP: dict[DifficultyMode, str] = {
    DifficultyMode.EASY: "DifficultyMapEasy.json",
    DifficultyMode.MEDIUM: "DifficultyMapMedium.json",
    DifficultyMode.HARD: "DifficultyMapHard.json",
}


class GameRoom:
    """Représente une partie multijoueur (ou solo) active hébergée sur le serveur."""

    def __init__(self, room_id: str, party: Party) -> None:
        self.room_id = room_id
        self.launch_mode = party.launch_mode
        self.difficulty = party.difficulty
        self.player_pseudos = list(party.members)
        self.player_classes: list[str] = []
        self.serializer = StateSerializer()

        if party.launch_mode == LaunchMode.LOAD:
            self._init_from_save(party)
        else:
            self._init_new_game(party)

        # Réseau & Concurrence : player_index (0 ou 1) -> WebSocket actif
        self.sockets: dict[int, WebSocket] = {}
        self.lock = asyncio.Lock()

        self.active_player_index: int = 0
        self.rolled_players: set[int] = set()
        self.assigned_players: set[int] = set()
        self.rewarded_players: set[int] = set()


    def _init_new_game(self, party: Party) -> None:
        """Initialise une nouvelle partie via GameManager.new_game(map_path, players)."""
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
        """Charge une partie sauvegardée via GameManager.from_save(save_json)."""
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
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as tmp:
            json.dump(data, tmp)
            return tmp.name

    @staticmethod
    def _cleanup_temp_file(path: str) -> None:
        if os.path.exists(path):
            os.remove(path)

    def get_player_index_by_pseudo(self, pseudo: str) -> int | None:
        try:
            return self.player_pseudos.index(pseudo)
        except ValueError:
            return None

    async def broadcast(self, payload: dict[str, Any]) -> None:
        """Diffuse un message JSON à tous les joueurs connectés à cette salle."""
        disconnected: list[int] = []
        for idx, ws in self.sockets.items():
            try:
                await ws.send_json(payload)
            except (WebSocketDisconnect, RuntimeError, OSError):
                disconnected.append(idx)

        for idx in disconnected:
            self.sockets.pop(idx, None)

    async def send_to_player(self, player_index: int, payload: dict[str, Any]) -> None:
        """Envoie un message ciblé à un seul joueur (ex: erreur métier IActionError)."""
        ws = self.sockets.get(player_index)
        if ws:
            await ws.send_json(payload)