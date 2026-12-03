"""Use the administrator-only REST API routes."""

import threading
from dataclasses import dataclass
from typing import Any, cast

from ocd_app.services.ApiClient import ApiClient
from ocd_app.shared.IAuthService import IAuthService


@dataclass(frozen=True)
class AdminPlayer:
    """A player row returned to the administrator screen."""

    id: int
    username: str
    is_admin: bool


class AdminRequestError(RuntimeError):
    """An admin API request failed with an HTTP status or connection error."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"Admin API request failed with status {status_code}")


class HttpAdminService:
    """Lists and manages accounts using the currently authenticated admin session."""

    def __init__(self, auth: IAuthService, client: ApiClient | None = None) -> None:
        self.auth = auth
        self.client = ApiClient() if client is None else client
        self._refresh_lock = threading.Lock()

    def list_players(self) -> list[AdminPlayer]:
        status, body = self._request("GET", "/admin/users")
        if status != 200 or not isinstance(body, list):
            raise AdminRequestError(status)
        rows = cast(list[dict[str, Any]], body)
        return [
            AdminPlayer(
                id=int(row["id"]),
                username=str(row["username"]),
                is_admin=row["is_admin"] is True,
            )
            for row in rows
        ]

    def set_password(self, player_id: int, password: str) -> None:
        status, _ = self._request(
            "PUT", f"/admin/users/{player_id}/password", {"password": password}
        )
        if status not in (200, 204):
            raise AdminRequestError(status)

    def set_admin_role(self, player_id: int, is_admin: bool) -> None:
        status, _ = self._request(
            "PUT",
            f"/admin/users/{player_id}/role",
            {"is_admin": is_admin},
        )
        if status not in (200, 204):
            raise AdminRequestError(status)

    def delete_player(self, player_id: int) -> None:
        status, _ = self._request("DELETE", f"/admin/users/{player_id}")
        if status not in (200, 204):
            raise AdminRequestError(status)

    def _request(
        self, method: str, path: str, body: object = None
    ) -> tuple[int, Any]:
        token = self.auth.token()
        if token is None:
            return 401, None
        status, answer = self.client.request(method, path, body, token)
        if status == 401:
            with self._refresh_lock:
                new_token = self.auth.token()
                if new_token == token and self.auth.refresh(token):
                    new_token = self.auth.token()
            if new_token is not None and new_token != token:
                status, answer = self.client.request(method, path, body, new_token)
        if status == 401:
            self.auth.expire()
        return status, answer
