"""State of the Login / Register screen, independent from pygame."""

from __future__ import annotations

import threading
from collections.abc import Callable
from enum import Enum
from typing import TYPE_CHECKING

from ocd_app.services.AuthResult import AuthResult
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.ui.Observable import Observable, Readable
from ocd_app.view_models.AuthMode import AuthMode
from ocd_app.view_models.LoginField import LoginField

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager


class LoginMessage(Enum):
    """Semantic messages shown by the login screen."""

    NONE = "none"
    SESSION_EXPIRED = "session_expired"
    CREDENTIALS_REQUIRED = "credentials_required"
    WRONG_CREDENTIALS = "wrong_credentials"
    PSEUDO_TAKEN = "pseudo_taken"
    INVALID_PSEUDO = "invalid_pseudo"
    SERVER_UNREACHABLE = "server_unreachable"


_MESSAGES: dict[AuthResult, LoginMessage] = {
    AuthResult.WRONG_CREDENTIALS: LoginMessage.WRONG_CREDENTIALS,
    AuthResult.PSEUDO_TAKEN: LoginMessage.PSEUDO_TAKEN,
    AuthResult.INVALID_PSEUDO: LoginMessage.INVALID_PSEUDO,
    AuthResult.SERVER_UNREACHABLE: LoginMessage.SERVER_UNREACHABLE,
}


class LoginViewModel:
    """
    The pseudo and the password typed by the player, and what happens when they are sent.

    Attributes:
        MAX_PSEUDO_LENGTH, MAX_PASSWORD_LENGTH (int): The maximum number of characters of each field.
        auth (IAuthService): Where the accounts are checked and created, and the session kept.
        navigation_manager (NavigationManager | None): Opens the main menu once logged in (None in some tests).
        mode (Observable[AuthMode]): Login or registration.
        focused (Observable[LoginField]): The field that receives the typed text.
        pseudo (Observable[str]): The typed pseudo.
        password (Observable[str]): The typed password.
        password_display (Readable[str]): The password hidden behind stars.
        message (Observable[LoginMessage]): The last message to display.
        sending (Observable[bool]): Whether a request is waiting for the answer of the API.

    Methods:
        focus(self, field: LoginField) -> bool:
            Choose the field that receives the text.
        focus_next(self) -> None:
            Go to the other field.
        type_text(self, text: str) -> bool:
            Add text to the focused field.
        erase(self) -> bool:
            Remove the last character of the focused field.
        toggle_mode(self) -> None:
            Switch between login and registration.
        start_thread(job) -> None:
            Run a job in a new thread (how the request is sent by default).
        submit(self) -> bool:
            Send the pseudo and the password, in the background.
        finish(self) -> bool | None:
            Apply the answer of the API once it came.
        poll(self, dt_ms: int = 0) -> None:
            Called at each frame: open the main menu once logged in.
    """

    MAX_PSEUDO_LENGTH: int = 32
    MAX_PASSWORD_LENGTH: int = 16

    def __init__(
        self, auth: IAuthService | None = None, navigation_manager: NavigationManager | None = None
    ) -> None:
        """
        Create an empty login form.

        Args:
            auth (IAuthService | None): Where the accounts are checked and created (the shared service if not given).
            navigation_manager (NavigationManager | None): Opens the main menu once logged in.
        """
        self.auth = IAuthService.instance() if auth is None else auth
        self.navigation_manager = navigation_manager
        self.mode: Observable[AuthMode] = Observable(AuthMode.LOGIN)
        self.focused: Observable[LoginField] = Observable(LoginField.PSEUDO)
        self.pseudo: Observable[str] = Observable("")
        self.password: Observable[str] = Observable("")
        self.password_display: Readable[str] = self.password.map(lambda password: "*" * len(password))
        self.message: Observable[LoginMessage] = Observable(LoginMessage.NONE)
        self.sending: Observable[bool] = Observable(False)
        # Written by the thread of the request, read by the game loop (finish).
        self._result: AuthResult | None = None
        if self.auth.session.expired:
            self.auth.session.expired = False
            self.message.value = LoginMessage.SESSION_EXPIRED

    def focus(self, field: LoginField) -> bool:
        """
        Choose the field that receives the text.

        Args:
            field (LoginField): The field to focus.

        Returns:
            bool: True if the focus changed.
        """
        changed = field is not self.focused.value
        self.focused.value = field
        return changed

    def focus_next(self) -> None:
        """Go to the other field."""
        self.focused.value = LoginField.PASSWORD if self.focused.value is LoginField.PSEUDO else LoginField.PSEUDO

    def type_text(self, text: str) -> bool:
        """
        Add printable text to the focused field, up to its maximum length.

        Args:
            text (str): The typed text.

        Returns:
            bool: True if the field changed.
        """
        field = self._field()
        current = field.value
        new_value = current + "".join(char for char in text if char.isprintable())
        max_length = (
            self.MAX_PSEUDO_LENGTH
            if self.focused.value is LoginField.PSEUDO
            else self.MAX_PASSWORD_LENGTH
        )
        field.value = new_value[:max_length]
        return field.value != current

    def erase(self) -> bool:
        """Remove the last character of the focused field. Returns True if a character was removed."""
        field = self._field()
        current = field.value
        field.value = current[:-1]
        return current != ""

    def toggle_mode(self) -> None:
        """Switch between login and registration, and clear the message."""
        self.mode.value = AuthMode.REGISTER if self.mode.value is AuthMode.LOGIN else AuthMode.LOGIN
        self.message.value = LoginMessage.NONE

    @staticmethod
    def start_thread(job: Callable[[], None]) -> None:
        """
        Run a job in a new thread, which doesn't keep the application open.

        Args:
            job (Callable[[], None]): The job.
        """
        threading.Thread(target=job, daemon=True).start()

    def submit(self) -> bool:
        """
        Send the pseudo and the password to log in or to register, in the background: the API
        takes a while to check a password (Argon2), and the game must not freeze meanwhile.

        Returns:
            bool: True if the request is sent (finish gives its result), False if a field is
                empty (with a message) or a request is already waiting.
        """
        if self.sending.value:
            return False
        pseudo, password = self.pseudo.value, self.password.value
        if not pseudo or not password:
            self.message.value = LoginMessage.CREDENTIALS_REQUIRED
            return False
        send = self.auth.login if self.mode.value is AuthMode.LOGIN else self.auth.register
        self._result = None
        self.sending.value = True

        def request() -> None:
            self._result = send(pseudo, password)

        self.start_thread(request)
        return True

    def finish(self) -> bool | None:
        """
        Apply the answer of the API once it came (called at each frame).

        Returns:
            bool | None: None while there is no answer (or no request); then, once, True if the
                player is logged in, False with a message (and the password cleared) otherwise.
        """
        result = self._result
        if not self.sending.value or result is None:
            return None
        self._result = None
        self.sending.value = False
        if result is not AuthResult.OK:
            self.message.value = _MESSAGES[result]
            self.password.value = ""
            return False
        self.message.value = LoginMessage.NONE
        return True

    def poll(self, dt_ms: int = 0) -> None:
        """
        Called at each frame: apply the answer of the API, and open the main menu once logged in.

        Args:
            dt_ms (int): The time since the last frame (unused: the answer is waited for, not timed).
        """
        del dt_ms
        if self.finish() is True and self.navigation_manager is not None:
            # Imported here: the main menu leads back to this screen (log out).
            from ocd_app.views.HomeView import HomeView

            self.navigation_manager.goto(HomeView)

    def _field(self) -> Observable[str]:
        """The value of the focused field."""
        return self.pseudo if self.focused.value is LoginField.PSEUDO else self.password
