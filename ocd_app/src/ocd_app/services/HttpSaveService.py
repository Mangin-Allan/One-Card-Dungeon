"""Keep the saved games of the logged player in the REST API."""

from datetime import datetime
from typing import Any, cast
from urllib.parse import quote

from ocd_app.services.ApiClient import ApiClient
from ocd_app.services.SaveSummary import SaveSummary
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.ISaveService import ISaveService


class HttpSaveService(ISaveService):
    """
    The saves kept by the API under /saves, sent with the token of the session.

    The API takes player 1 from the token; player 2 is the partner of the session,
    whose id is asked to GET /players/?username=. The list only shows the saves of the
    current party: alone, the solo saves; with bob, the saves with bob (filtered in SQL by the API).

    A request refused with 401 (expired access token) renews the tokens and is sent again; if the
    session can't be renewed, it ends and the game goes back to the login screen.

    Attributes:
        auth (IAuthService): Who is logged in, with the token (renewed in time) and the partner.
        client (ApiClient): Sends the requests.
        MAX_SAVES (int): How many saves are listed at most.
    """

    MAX_SAVES: int = 100

    def __init__(self, auth: IAuthService, client: ApiClient | None = None) -> None:
        """
        Create the service.

        Args:
            auth (IAuthService): Who is logged in, and the token of the session.
            client (ApiClient | None): Sends the requests (to Config.API_URL if not given).
        """
        self.auth = auth
        self.session = auth.session
        self.client = ApiClient() if client is None else client

    def _request(self, method: str, path: str, body: object = None) -> tuple[int, Any]:
        """Send a request with the access token; on 401, renew the tokens once and send it again."""
        token = self.auth.token()
        if token is None:
            return 401, None
        status, answer = self.client.request(method, path, body, token)
        if status == 401 and self.auth.refresh(token):
            status, answer = self.client.request(method, path, body, self.auth.token())
        if status == 401:
            self.auth.expire()
        return status, answer

    def list_saves(self) -> list[SaveSummary]:
        """
        The saves of the logged player, newest first.

        Returns:
            list[SaveSummary]: The saves; empty if the API can't be reached.
        """
        try:
            partner_id = self._partner_id()
        except LookupError:
            return []
        # Solo: no player 2 (None, "IS NULL" in SQL). Party: player 2 is the partner.
        # The API already keeps the saves of the logged player only.
        player2 = {"field": "id_player_2", "value": None if partner_id is None else str(partner_id)}
        search = {"filters": player2, "order": {"saved_at": "DEC"}, "count": self.MAX_SAVES}
        status, body = self._request("POST", "/saves/search", search)
        if status != 200:
            return []
        saves: list[dict[str, object]] = body["data"]
        return [
            SaveSummary(
                id=int(str(save["id"])),
                name=str(save["name"]),
                saved_at=datetime.fromisoformat(str(save["saved_at"])),
                players=tuple(str(player) for player in cast(list[object], save.get("players") or [])),
                is_crash=save.get("is_crash") is True,
                base_id=None if save.get("id_base_save") is None else int(str(save["id_base_save"])),
            )
            for save in saves
        ]

    def load(self, save_id: int) -> str | None:
        """
        Read the content of a save.

        Args:
            save_id (int): The identifier of the save.

        Returns:
            str | None: The JSON of the saved game, or None if it can't be read.
        """
        status, body = self._request("GET", f"/saves/{save_id}")
        if status != 200:
            return None
        return str(body["data"])

    def save(self, save_id: int | None, name: str, data: str) -> int | None:
        """
        Create a save, or replace it when the game was already saved.

        Args:
            save_id (int | None): The save of this game, None the first time.
            name (str): The identifier of the game.
            data (str): The JSON of the game.

        Returns:
            int | None: The identifier of the save, or None if it failed (API unreachable,
                partner unknown...).
        """
        return self._write(save_id, {"name": name, "data": data})

    def save_crash(self, crash_id: int | None, base_id: int | None, name: str, data: str) -> int | None:
        """
        Create or replace the crash copy of a game (saves/crash_<players>_<id>.json).

        Args:
            crash_id (int | None): The crash copy of this game, None until it is written.
            base_id (int | None): The save the game was loaded from, None for a game never saved.
            name (str): The identifier of the game.
            data (str): The JSON of the game.

        Returns:
            int | None: The identifier of the crash copy, or None if it failed.
        """
        return self._write(crash_id, {"name": name, "data": data, "is_crash": True, "id_base_save": base_id})

    def _write(self, save_id: int | None, save: dict[str, object]) -> int | None:
        """POST a new save, or PUT an existing one, with the partner as player 2."""
        try:
            partner_id = self._partner_id()
        except LookupError:
            return None
        body_sent = {**save, "id_player_2": partner_id}
        if save_id is None:
            status, body = self._request("POST", "/saves/", body_sent)
        else:
            status, body = self._request("PUT", f"/saves/{save_id}", body_sent)
        if status != 200:
            return None
        return int(body["id"])

    def _partner_id(self) -> int | None:
        """
        The id of the partner of the session in the API.

        Returns:
            int | None: The id, or None when playing alone.

        Raises:
            LookupError: If the partner can't be found (unknown, or API unreachable).
        """
        if self.session.partner is None:
            return None
        status, body = self._request("GET", f"/players/?username={quote(self.session.partner)}")
        if status != 200:
            raise LookupError(self.session.partner)
        return int(body["id"])

    def delete(self, save_id: int) -> bool:
        """
        Delete a save.

        Args:
            save_id (int): The identifier of the save.

        Returns:
            bool: True if the save was deleted.
        """
        status, _ = self._request("DELETE", f"/saves/{save_id}")
        return status == 200
