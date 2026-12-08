from typing import Any

import httpx
from ocd_app.services.Config import Config
from ocd_app.services.LeaveError import LeaveError
from ocd_app.services.PartyError import PartyError
from ocd_app.services.PartyInvite import PartyInvite
from ocd_app.services.PartyStatus import PartyStatus
from ocd_app.services.WebSocketBridge import WebSocketBridge
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor


class ApiPartyService(IPartyService):
    """
    Client réseau pour le lobby et la configuration collaborative d'équipe.

    The access token is asked to the auth service at each use, not kept: it expires after
    15 minutes, and is renewed by `IAuthService.refresh` when the game server refuses it.

    The messages of the lobby come in the thread of the WebSocket: they are applied to the
    observables on the thread of the game loop (``MainThreadExecutor``), by ``_handle_message``.
    """

    def __init__(
        self,
        pseudo: str,
        auth: IAuthService | None = None,
        http_base: str = Config.GAME_SERVER_URL,
        ws_base: str = Config.GAME_SOCKET_URL,
    ) -> None:
        super().__init__()
        self.pseudo = pseudo
        self.auth = IAuthService.instance() if auth is None else auth
        self.http_base = http_base.rstrip("/")
        self.ws_base = ws_base.rstrip("/")
        self.connected.value = False  # until the WebSocket is open

        self.bridge = WebSocketBridge(
            base_url=self.ws_base,
            auth={"channel": "lobby", "pseudo": pseudo},
            on_message=self._receive,
            on_connect=lambda: MainThreadExecutor.call_soon(lambda: self._set_connected(True)),
            on_disconnect=lambda: MainThreadExecutor.call_soon(lambda: self._set_connected(False)),
            auth_service=self.auth,
        )
        self.bridge.start()

    def _set_connected(self, connected: bool) -> None:
        self.connected.value = connected

    def _receive(self, msg: dict[str, Any]) -> None:
        """A message of the lobby, in the thread of the WebSocket: applied by the game loop."""
        MainThreadExecutor.call_soon(lambda: self._handle_message(msg))

    def _handle_message(self, msg: dict[str, Any]) -> None:
        """Apply a message of the lobby to the state (on the thread of the game loop)."""
        msg_type = msg.get("type")

        match msg_type:
            case "PARTY_UPDATED":
                self.party = msg["party"]
                if self.leave_status == "PENDING":
                    self.leave_status = "DONE"
                elif len(self.party.get("members", [])) > 1:
                    self.last_error = PartyError.NONE
                    self.last_error_message = ""
                    self.invite_status = PartyStatus.ACCEPTED
                elif self.invite_status is PartyStatus.PENDING:
                    self.last_error = PartyError.INVITE_DECLINED
                    self.last_error_message = ""
                    self.invite_status = PartyStatus.ERROR

            case "INVITE_SENT":
                self.last_error = PartyError.NONE
                self.last_error_message = ""

            case "INVITE_DECLINED":
                self.last_error = PartyError.INVITE_DECLINED
                self.last_error_message = ""
                self.invite_status = PartyStatus.ERROR

            case "INVITE_ERROR":
                reason = msg.get("reason")
                self.last_error = (
                    PartyError.__members__.get(reason, PartyError.OTHER)
                    if isinstance(reason, str)
                    else PartyError.OTHER
                )
                self.last_error_message = ""
                self.invite_status = PartyStatus.ERROR

            case "PARTY_INVITE":
                self.receive_invite(PartyInvite(str(msg["invite_id"]), str(msg["from"])))

            case "GAME_READY":
                self.game_ready_event = msg

            case "SEARCH_RESULTS":
                pass

            case "ERROR":
                if self.leave_status == "PENDING":
                    self.last_error_message = str(msg.get("message", "No error message from API!"))
                    self.last_leave_error = self._leave_error(self.last_error_message)
                    self.leave_status = "ERROR"
                else:
                    reason = msg.get("message")
                    self.last_error = (
                        PartyError.__members__.get(reason, PartyError.OTHER)
                        if isinstance(reason, str)
                        else PartyError.OTHER
                    )
                    self.last_error_message = (
                        "" if isinstance(reason, str) and reason in PartyError.__members__ else str(reason or "")
                    )
                    if reason == "CANNOT_INVITE_SELF":
                        self.last_error = PartyError.CANNOT_INVITE_SELF
                    elif reason == "PLAYER_OFFLINE":
                        self.last_error = PartyError.PLAYER_OFFLINE
                    elif reason == "PARTY_FULL":
                        self.last_error = PartyError.PARTY_FULL
                    self.invite_status = PartyStatus.ERROR

            case _:
                self.last_error = PartyError.OTHER
                self.last_error_message = f"Unknown message type: {msg_type}"

    def invite(self, sender: str, receiver: str) -> bool:
        """Envoie l'invitation de manière non-bloquante (0 freeze Pygame)."""
        self.last_error = PartyError.NONE
        self.last_error_message = ""
        self.invite_status = PartyStatus.PENDING
        self.bridge.send({"type": "SEND_INVITE", "to": receiver})
        return True

    # --- Méthodes du salon collaboratif ---
    def accept_invite(self, invite_id: str) -> None:
        super().accept_invite(invite_id)
        self.bridge.send({"type": "ACCEPT_INVITE", "invite_id": invite_id})

    def decline_invite(self, invite_id: str) -> None:
        super().decline_invite(invite_id)
        self.bridge.send({"type": "DECLINE_INVITE", "invite_id": invite_id})

    def leave_party(self) -> bool:
        """Ask the lobby to dissolve the current group and report the updated party to both players."""
        if len(self.party.get("members", [])) < 2:
            self.last_leave_error = LeaveError.NOT_IN_PARTY
            self.leave_status = "ERROR"
            return False
        if not self.bridge.is_connected:
            self.last_leave_error = LeaveError.CONNECTION_LOST
            self.leave_status = "ERROR"
            return False

        self.last_error_message = ""
        self.last_leave_error = LeaveError.NONE
        self.leave_status = "PENDING"
        self.bridge.send({"type": "LEAVE_PARTY"})
        return True

    @staticmethod
    def _leave_error(message: str) -> LeaveError:
        """
        Why the lobby refused to split the party, from the message of its ERROR.

        Args:
            message (str): The message of the lobby: a code (NOT_IN_PARTY), or the words of a
                server that does not know LEAVE_PARTY yet.

        Returns:
            LeaveError: The reason.
        """
        # Ideally the server would send a code (e.g. UNKNOWN_MESSAGE_TYPE) instead of words to match;
        # an old server never will, though, so its words are recognised here.
        if "LEAVE_PARTY" in message and ("inconnu" in message.lower() or "unknown" in message.lower()):
            return LeaveError.SERVER_NEEDS_UPDATE
        error = LeaveError.__members__.get(message, LeaveError.OTHER)
        return LeaveError.OTHER if error is LeaveError.NONE else error

    def leave_party_and_wait(self) -> bool:
        """
        Ask the lobby to dissolve the group and wait for the server's acknowledgement (at most
        2 seconds: run it with ``Tasks.run``). The state is left to the PARTY_UPDATED message.

        Returns:
            bool: Whether the server got the request.
        """
        return self.bridge.send_and_wait({"type": "LEAVE_PARTY"})

    def select_class(self, player_class: str) -> None:
        self.bridge.send({"type": "SELECT_CLASS", "player_class": player_class})

    def set_difficulty(self, difficulty: str, custom_map_data: dict[str, Any] | None = None) -> None:
        self.bridge.send({
            "type": "SET_DIFFICULTY",
            "difficulty": difficulty,
            "custom_map_data": custom_map_data,
        })

    def set_launch_mode(
        self, mode: str, save_id: str | None = None, save_data: dict[str, Any] | None = None
    ) -> None:
        self.bridge.send({
            "type": "SET_LAUNCH_MODE",
            "launch_mode": mode,
            "save_id": save_id,
            "save_data": save_data,
        })

    def launch_game(self) -> dict[str, Any]:
        """
        Appelé uniquement par le chef d'équipe pour démarrer la partie.

        Refused with 401 (expired access token), the tokens are renewed and the request is sent
        again once; if the session can't be renewed, it ends (back to the login screen).

        Raises:
            httpx.HTTPError: If the game server can't be reached or refuses to start the game.
        """
        with httpx.Client(trust_env=False, timeout=5.0) as client:
            token = self.auth.token()
            res = self._post_room(client, token)
            if res.status_code == 401 and self.auth.refresh(token):
                res = self._post_room(client, self.auth.token())
            if res.status_code == 401:
                self.auth.expire()
            res.raise_for_status()
            return res.json()

    def _post_room(self, client: httpx.Client, token: str | None) -> httpx.Response:
        return client.post(
            f"{self.http_base}/api/rooms/",
            headers={"Authorization": f"Bearer {token}"} if token else {},
            json={
                "party_id": self.party["party_id"],
                "requester_pseudo": self.pseudo,
            },
        )

    def close(self) -> None:
        """Leave the lobby: the connection is closed, the other players see the player go."""
        self.bridge.close()