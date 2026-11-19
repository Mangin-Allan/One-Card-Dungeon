from typing import Any

import httpx
from ocd_app.services.IPartyService import IPartyService
from ocd_app.services.WebSocketBridge import WebSocketBridge


class ApiPartyService(IPartyService):
    """Client réseau pour le lobby et la configuration collaborative d'équipe."""

    def __init__(
        self,
        pseudo: str,
        http_base: str = "http://127.0.0.1:8000",
        ws_base: str = "ws://127.0.0.1:8000",
    ) -> None:
        self.pseudo = pseudo
        self.http_base = http_base
        self.party: dict[str, Any] = {}
        self.pending_invites: list[dict[str, Any]] = []
        self.game_ready_event: dict[str, Any] | None = None
        self.last_error: str = ""
        self.invite_status: str = "IDLE"  # "IDLE" | "PENDING" | "ACCEPTED" | "ERROR"

        self.bridge = WebSocketBridge(f"{ws_base}/ws/lobby/{pseudo}", on_message=self._handle_message)
        self.bridge.start()

    def _handle_message(self, msg: dict[str, Any]) -> None:
        msg_type = msg.get("type")

        if msg_type == "PARTY_UPDATED":
            self.party = msg["party"]
            if len(self.party.get("members", [])) > 1:
                self.last_error = ""
                self.invite_status = "ACCEPTED"

        elif msg_type == "INVITE_DECLINED":
            self.last_error = "INVITE_DECLINED"
            self.invite_status = "ERROR"

        elif msg_type == "INVITE_ERROR":
            self.last_error = msg.get("reason", "PLAYER_OFFLINE")
            self.invite_status = "ERROR"

        elif msg_type == "PARTY_INVITE":
            self.pending_invites.append(msg)

        elif msg_type == "GAME_READY":
            self.game_ready_event = msg

    def invite(self, sender: str, receiver: str) -> bool:
        """Envoie l'invitation de manière non-bloquante (0 freeze Pygame)."""
        self.last_error = ""
        self.invite_status = "PENDING"
        self.bridge.send({"type": "SEND_INVITE", "to": receiver})
        return True
    
    # --- Méthodes du salon collaboratif ---
    def accept_invite(self, invite_id: str) -> None:
        self.bridge.send({"type": "ACCEPT_INVITE", "invite_id": invite_id})

    def decline_invite(self, invite_id: str) -> None:
        self.bridge.send({"type": "DECLINE_INVITE", "invite_id": invite_id})

    def select_class(self, player_class: str) -> None:
        self.bridge.send({"type": "SELECT_CLASS", "player_class": player_class})

    def set_difficulty(self, difficulty: str, custom_map_data: dict[str, str] | None = None) -> None:
        self.bridge.send({
            "type": "SET_DIFFICULTY",
            "difficulty": difficulty,
            "custom_map_data": custom_map_data,
        })

    def set_launch_mode(self, mode: str, save_id: str | None = None, save_data: dict[str, str] | None = None) -> None:
        self.bridge.send({
            "type": "SET_LAUNCH_MODE",
            "launch_mode": mode,
            "save_id": save_id,
            "save_data": save_data,
        })

    def launch_game(self) -> dict[str, Any]:
        """Appelé uniquement par le chef d'équipe pour démarrer la partie."""
        with httpx.Client(trust_env=False, timeout=5.0) as client:
            res = client.post(
                f"{self.http_base}/api/rooms/",
                json={
                    "party_id": self.party["party_id"],
                    "requester_pseudo": self.pseudo,
                },
            )
            res.raise_for_status()
            return res.json()