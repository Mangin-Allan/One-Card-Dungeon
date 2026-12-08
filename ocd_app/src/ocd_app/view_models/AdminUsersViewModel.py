"""State and account-management actions for the administrator screen."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol

from ocd_app.services.HttpAdminService import (
    AdminPlayer,
    AdminRequestError,
    HttpAdminService,
)
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Observable import Observable, Readable, computed

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager

# What the status line says: a translation key, and the HTTP status of a failed request.
AdminStatus = tuple[str, int | None]


class AdminService(Protocol):
    """Account operations required by the admin screen."""

    def list_players(self) -> list[AdminPlayer]: ...

    def set_password(self, player_id: int, password: str) -> None: ...

    def set_admin_role(self, player_id: int, is_admin: bool) -> None: ...

    def delete_player(self, player_id: int) -> None: ...


class AdminUsersViewModel:
    """
    The accounts, the selected one, the typed password, and the requests sent to the API.

    The requests run in the background (``tasks``); their answer is applied when it comes.

    Attributes:
        MAX_PASSWORD_LENGTH (int): The maximum number of characters of a password.
        auth (IAuthService): The session of the administrator.
        service (AdminService): Where the accounts are read and changed.
        navigation_manager (NavigationManager | None): Used to leave the screen (None in some tests).
        players (Observable[tuple[AdminPlayer, ...]]): The accounts, as the API last gave them.
        selected_id (Observable[int | None]): The id of the selected account.
        password (Observable[str]): The new password typed for the selected account.
        password_focused (Observable[bool]): Whether the typed keys go to the password field.
        busy (Observable[bool]): Whether a request is waiting for the API.
        confirming_delete (Observable[bool]): Whether the deletion waits for a confirmation.
        status_key (Observable[str]): The translation key of the result of the last request.
        status_code (Observable[int | None]): The HTTP status of the last failed request.
        status (Readable[AdminStatus]): What the status line says now.
        can_set_password, can_delete, can_toggle_admin_role (Readable[bool]): Which actions are allowed.
        role_button_key (Readable[str]): The translation key of the role action (promote or demote).
        tasks (Tasks): The request in progress (cancelled when the screen goes away).
    """

    MAX_PASSWORD_LENGTH: int = 16

    def __init__(
        self,
        auth: IAuthService | None = None,
        service: AdminService | None = None,
        navigation_manager: NavigationManager | None = None,
    ) -> None:
        """
        Create the state and ask the API for the accounts.

        Args:
            auth (IAuthService | None): The session of the administrator (the shared service if not given).
            service (AdminService | None): Where the accounts are read and changed (the API if not given).
            navigation_manager (NavigationManager | None): Used to leave the screen.
        """
        self.auth = IAuthService.instance() if auth is None else auth
        self.service = HttpAdminService(self.auth) if service is None else service
        self.navigation_manager = navigation_manager
        self.players: Observable[tuple[AdminPlayer, ...]] = Observable(())
        self.selected_id: Observable[int | None] = Observable(None)
        self.password: Observable[str] = Observable("")
        self.password_focused: Observable[bool] = Observable(False)
        self.busy: Observable[bool] = Observable(False)
        self.confirming_delete: Observable[bool] = Observable(False)
        self.status_key: Observable[str] = Observable("admin_loading")
        self.status_code: Observable[int | None] = Observable(None)

        self.status: Readable[AdminStatus] = computed(
            self._status, self.status_key, self.status_code, self.confirming_delete, self.busy
        )
        selection = (self.players, self.selected_id, self.busy)
        self.can_set_password: Readable[bool] = computed(self._can_set_password, *selection, self.password)
        self.can_delete: Readable[bool] = computed(self._can_delete, *selection)
        self.can_toggle_admin_role: Readable[bool] = computed(self._can_toggle_admin_role, *selection)
        self.role_button_key: Readable[str] = computed(self._role_button_key, self.players, self.selected_id)

        self.tasks = Tasks()
        self._start_request(self.service.list_players)

    # --- derived state ------------------------------------------------------------

    @property
    def selected_player(self) -> AdminPlayer | None:
        """The currently selected account, if it is still in the list."""
        return next(
            (player for player in self.players.value if player.id == self.selected_id.value),
            None,
        )

    def _status(self) -> AdminStatus:
        if self.status_code.value is not None:
            return self.status_key.value, self.status_code.value
        if self.confirming_delete.value:
            return "admin_delete_warning", None
        if self.busy.value:
            return "admin_loading", None
        return self.status_key.value, None

    def _can_set_password(self) -> bool:
        return self.selected_player is not None and bool(self.password.value) and not self.busy.value

    def _can_delete(self) -> bool:
        player = self.selected_player
        return player is not None and player.username != self.auth.session.player and not self.busy.value

    def _can_toggle_admin_role(self) -> bool:
        player = self.selected_player
        admin_count = sum(candidate.is_admin for candidate in self.players.value)
        return (
            player is not None
            and player.username != self.auth.session.player
            and not self.busy.value
            and (not player.is_admin or admin_count > 1)
        )

    def _role_button_key(self) -> str:
        player = self.selected_player
        return "admin_demote" if player is not None and player.is_admin else "admin_promote"

    # --- actions --------------------------------------------------------------------

    def select_row(self, row: int) -> None:
        """Select a row, expressed as an index in the complete player list."""
        players = self.players.value
        if 0 <= row < len(players):
            self.selected_id.value = players[row].id

    def focus_password(self, focused: bool = True) -> None:
        """Send the typed keys to the password field, or not."""
        self.password_focused.value = focused

    def type_password(self, text: str) -> bool:
        """Append printable password characters up to the supported limit."""
        if self.busy.value:
            return False
        previous = self.password.value
        updated = previous + "".join(char for char in text if char.isprintable())
        self.password.value = updated[: self.MAX_PASSWORD_LENGTH]
        return self.password.value != previous

    def erase_password(self) -> bool:
        """Remove the last password character."""
        if self.busy.value or not self.password.value:
            return False
        self.password.value = self.password.value[:-1]
        return True

    def set_password(self) -> bool:
        """Set the selected player's password and refresh the list."""
        player = self.selected_player
        password = self.password.value
        if player is None or not password or self.busy.value or self.confirming_delete.value:
            return False
        player_id = player.id

        def operation() -> list[AdminPlayer]:
            self.service.set_password(player_id, password)
            return self.service.list_players()

        return self._start_request(operation, "admin_password_changed", clear_password=True)

    def toggle_admin_role(self) -> bool:
        """Promote or demote the selected player and refresh the list."""
        player = self.selected_player
        if player is None or not self.can_toggle_admin_role.value or self.confirming_delete.value:
            return False
        player_id, new_role = player.id, not player.is_admin

        def operation() -> list[AdminPlayer]:
            self.service.set_admin_role(player_id, new_role)
            return self.service.list_players()

        return self._start_request(operation, "admin_promoted" if new_role else "admin_demoted")

    def ask_delete(self) -> bool:
        """Enter the confirmation state for a deletable player."""
        if not self.can_delete.value:
            return False
        self.confirming_delete.value = True
        return True

    def delete_selected(self) -> bool:
        """Delete the selected player and refresh the list."""
        player = self.selected_player
        if player is None or not self.can_delete.value or not self.confirming_delete.value:
            return False
        player_id = player.id

        def operation() -> list[AdminPlayer]:
            self.service.delete_player(player_id)
            return self.service.list_players()

        return self._start_request(operation, "admin_player_deleted")

    def cancel_delete(self) -> bool:
        """Leave the delete confirmation state."""
        if not self.confirming_delete.value:
            return False
        self.confirming_delete.value = False
        return True

    def escape(self) -> None:
        """Cancel the deletion waiting for a confirmation, otherwise leave the screen."""
        if not self.cancel_delete():
            self.back()

    def back(self) -> None:
        """Go back to the main menu."""
        if self.navigation_manager is None:
            return
        # Imported here: the main menu opens this screen.
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)

    # --- requests -------------------------------------------------------------------

    def _start_request(
        self,
        operation: Callable[[], list[AdminPlayer]],
        success_message: str = "admin_loaded",
        clear_password: bool = False,
    ) -> bool:
        """
        Send a request in the background; it ends by reading the accounts again.

        Args:
            operation (Callable[[], list[AdminPlayer]]): The request, run in a thread.
            success_message (str): The translation key of the status once it succeeded.
            clear_password (bool): Whether the typed password is cleared once it succeeded.

        Returns:
            bool: False if another request is still waiting.
        """
        if self.busy.value:
            return False
        self.status_key.value = "admin_loading"
        self.status_code.value = None
        self.busy.value = True
        self.tasks.run(
            operation,
            lambda players: self._on_players(players, success_message, clear_password),
            self._on_failure,
        )
        return True

    def _on_players(self, players: list[AdminPlayer], success_message: str, clear_password: bool) -> None:
        """The request succeeded: show the accounts as the API gives them now."""
        self.players.value = tuple(players)
        if self.selected_player is None:
            self.selected_id.value = None  # the selected account was deleted
        self.status_code.value = None
        self.status_key.value = success_message
        if clear_password:
            self.password.value = ""
        self._end_request()

    def _on_failure(self, error: Exception) -> None:
        """The API refused the request or could not be reached: show its status."""
        if not isinstance(error, AdminRequestError):
            raise error  # a bug, not an answer of the API
        self.status_code.value = error.status_code
        self.status_key.value = "admin_request_failed"
        self._end_request()

    def _end_request(self) -> None:
        self.confirming_delete.value = False
        self.busy.value = False
