"""State and account-management actions for the administrator screen."""

import threading
from collections.abc import Callable
from typing import Protocol

from ocd_app.services.HttpAdminService import (
    AdminPlayer,
    AdminRequestError,
    HttpAdminService,
)
from ocd_app.shared.IAuthService import IAuthService


class AdminService(Protocol):
    """Account operations required by the admin screen."""

    def list_players(self) -> list[AdminPlayer]: ...

    def set_password(self, player_id: int, password: str) -> None: ...

    def set_admin_role(self, player_id: int, is_admin: bool) -> None: ...

    def delete_player(self, player_id: int) -> None: ...


class AdminUsersViewModel:
    """Owns account state, validation, asynchronous requests and result messages."""

    MAX_PASSWORD_LENGTH: int = 16

    def __init__(
        self,
        auth: IAuthService | None = None,
        service: AdminService | None = None,
    ) -> None:
        self.auth = IAuthService.instance() if auth is None else auth
        self.service = HttpAdminService(self.auth) if service is None else service
        self.players: list[AdminPlayer] = []
        self.selected_id: int | None = None
        self.password = ""
        self.scroll = 0
        self.busy = False
        self.confirming_delete = False
        self.status_key = "admin_loading"
        self.status_status: int | None = None
        self._result: tuple[list[AdminPlayer] | None, int | None] | None = None
        self._success_message = "admin_loaded"
        self._clear_password = False
        self._start_request(self.service.list_players)

    @property
    def selected_player(self) -> AdminPlayer | None:
        """The currently selected account, if it is still in the list."""
        return next(
            (player for player in self.players if player.id == self.selected_id),
            None,
        )

    @property
    def can_set_password(self) -> bool:
        """Whether the password action is available."""
        return (
            self.selected_player is not None
            and bool(self.password)
            and not self.busy
        )

    @property
    def can_delete(self) -> bool:
        """Whether the selected account may be deleted by the current admin."""
        player = self.selected_player
        return (
            player is not None
            and player.username != self.auth.session.player
            and not self.busy
        )

    @property
    def role_button_key(self) -> str:
        """Translation key for the role action of the selected account."""
        return (
            "admin_demote"
            if self.selected_player is not None and self.selected_player.is_admin
            else "admin_promote"
        )

    @property
    def can_toggle_admin_role(self) -> bool:
        """Whether role changes are allowed for the selected account."""
        player = self.selected_player
        admin_count = sum(candidate.is_admin for candidate in self.players)
        return (
            player is not None
            and player.username != self.auth.session.player
            and not self.busy
            and (not player.is_admin or admin_count > 1)
        )

    def scroll_by(self, amount: int, visible_rows: int) -> None:
        """Scroll the account list while keeping its viewport within its bounds."""
        self.scroll = max(
            0,
            min(max(0, len(self.players) - visible_rows), self.scroll + amount),
        )

    def select_row(self, row: int) -> None:
        """Select a visible row, expressed as an index in the complete player list."""
        if 0 <= row < len(self.players):
            self.selected_id = self.players[row].id

    def type_password(self, text: str) -> bool:
        """Append printable password characters up to the supported limit."""
        if self.busy:
            return False
        previous = self.password
        updated = previous + "".join(char for char in text if char.isprintable())
        self.password = updated[: self.MAX_PASSWORD_LENGTH]
        return self.password != previous

    def erase_password(self) -> bool:
        """Remove the last password character."""
        if self.busy or not self.password:
            return False
        self.password = self.password[:-1]
        return True

    def set_password(self) -> bool:
        """Set the selected player's password and refresh the list."""
        player = self.selected_player
        if player is None or not self.password or self.busy or self.confirming_delete:
            return False
        player_id, password = player.id, self.password

        def operation() -> list[AdminPlayer]:
            self.service.set_password(player_id, password)
            return self.service.list_players()

        return self._start_request(
            operation, "admin_password_changed", clear_password=True
        )

    def toggle_admin_role(self) -> bool:
        """Promote or demote the selected player and refresh the list."""
        player = self.selected_player
        if (
            player is None
            or not self.can_toggle_admin_role
            or self.confirming_delete
        ):
            return False
        new_role = not player.is_admin

        def operation() -> list[AdminPlayer]:
            self.service.set_admin_role(player.id, new_role)
            return self.service.list_players()

        return self._start_request(
            operation,
            "admin_promoted" if new_role else "admin_demoted",
        )

    def ask_delete(self) -> bool:
        """Enter the confirmation state for a deletable player."""
        if not self.can_delete:
            return False
        self.confirming_delete = True
        return True

    def delete_selected(self) -> bool:
        """Delete the selected player and refresh the list."""
        player = self.selected_player
        if player is None or not self.can_delete or not self.confirming_delete:
            return False
        player_id = player.id

        def operation() -> list[AdminPlayer]:
            self.service.delete_player(player_id)
            return self.service.list_players()

        return self._start_request(operation, "admin_player_deleted")

    def cancel_delete(self) -> bool:
        """Leave the delete confirmation state."""
        if not self.confirming_delete:
            return False
        self.confirming_delete = False
        return True

    def update(self, visible_rows: int) -> bool:
        """Apply one completed background request; return whether state changed."""
        result = self._result
        if result is None:
            return False
        self._result = None
        players, status = result
        self.busy = False
        self.confirming_delete = False
        if status is not None:
            self.status_key = "admin_request_failed"
            self.status_status = status
        else:
            self.players = players or []
            if self.selected_player is None:
                self.selected_id = None
            self.status_key = self._success_message
            self.status_status = None
            if self._clear_password:
                self.password = ""
                self._clear_password = False
        self.scroll_by(0, visible_rows)
        return True

    def _start_request(
        self,
        operation: Callable[[], list[AdminPlayer]],
        success_message: str = "admin_loaded",
        clear_password: bool = False,
    ) -> bool:
        if self.busy:
            return False
        self.busy = True
        self.status_key = "admin_loading"
        self.status_status = None
        self._success_message = success_message
        self._clear_password = clear_password

        def request() -> None:
            try:
                players = operation()
            except AdminRequestError as error:
                self._result = (None, error.status_code)
            else:
                self._result = (players, None)

        threading.Thread(target=request, daemon=True).start()
        return True
