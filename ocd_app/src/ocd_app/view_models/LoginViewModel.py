"""State of the Login / Register screen, independent from pygame."""

import threading
from collections.abc import Callable
from enum import Enum

from ocd_app.services.AuthResult import AuthResult
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.view_models.AuthMode import AuthMode
from ocd_app.view_models.LoginField import LoginField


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
        mode (AuthMode): Login or registration.
        focused (LoginField): The field that receives the typed text.
        pseudo (str): The typed pseudo.
        password (str): The typed password.
        message (LoginMessage): The last message to display.

    Methods:
        password_display (property) -> str:
            The password hidden behind stars.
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
        sending (property) -> bool:
            Whether a request is waiting for the answer of the API.
        start_thread(job) -> None:
            Run a job in a new thread (how the request is sent by default).
        submit(self) -> bool:
            Send the pseudo and the password, in the background.
        finish(self) -> bool | None:
            Apply the answer of the API once it came.
    """

    MAX_PSEUDO_LENGTH: int = 32
    MAX_PASSWORD_LENGTH: int = 16

    def __init__(self, auth: IAuthService | None = None) -> None:
        """
        Create an empty login form.

        Args:
            auth (IAuthService | None): Where the accounts are checked and created (the shared service if not given).
        """
        self.auth = IAuthService.instance() if auth is None else auth
        self.mode = AuthMode.LOGIN
        self.focused = LoginField.PSEUDO
        self.pseudo = ""
        self.password = ""
        self.message = LoginMessage.NONE
        self._sending = False
        # Written by the thread of the request, read by the game loop (finish).
        self._result: AuthResult | None = None
        if self.auth.session.expired:
            self.auth.session.expired = False
            self.message = LoginMessage.SESSION_EXPIRED

    @property
    def password_display(self) -> str:
        """The password hidden behind stars."""
        return "*" * len(self.password)

    def focus(self, field: LoginField) -> bool:
        """
        Choose the field that receives the text.

        Args:
            field (LoginField): The field to focus.

        Returns:
            bool: True if the focus changed.
        """
        changed = field is not self.focused
        self.focused = field
        return changed

    def focus_next(self) -> None:
        """Go to the other field."""
        self.focused = LoginField.PASSWORD if self.focused is LoginField.PSEUDO else LoginField.PSEUDO

    def type_text(self, text: str) -> bool:
        """
        Add printable text to the focused field, up to its maximum length.

        Args:
            text (str): The typed text.

        Returns:
            bool: True if the field changed.
        """
        current = self._value()
        new_value = current + "".join(char for char in text if char.isprintable())
        max_length = (
            self.MAX_PSEUDO_LENGTH
            if self.focused is LoginField.PSEUDO
            else self.MAX_PASSWORD_LENGTH
        )
        if len(new_value) > max_length:
            new_value = new_value[:max_length]
        self._set_value(new_value)
        return new_value != current

    def erase(self) -> bool:
        """Remove the last character of the focused field. Returns True if a character was removed."""
        current = self._value()
        self._set_value(current[:-1])
        return current != ""

    def toggle_mode(self) -> None:
        """Switch between login and registration, and clear the message."""
        self.mode = AuthMode.REGISTER if self.mode is AuthMode.LOGIN else AuthMode.LOGIN
        self.message = LoginMessage.NONE

    @property
    def sending(self) -> bool:
        """Whether a request is waiting for the answer of the API (the screen shows a loading)."""
        return self._sending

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
        if self._sending:
            return False
        if not self.pseudo or not self.password:
            self.message = LoginMessage.CREDENTIALS_REQUIRED
            return False
        send = self.auth.login if self.mode is AuthMode.LOGIN else self.auth.register
        pseudo, password = self.pseudo, self.password
        self._sending = True
        self._result = None

        def request() -> None:
            self._result = send(pseudo, password)

        self.start_thread(request)
        return True

    def finish(self) -> bool | None:
        """
        Apply the answer of the API once it came (called by the screen at each frame).

        Returns:
            bool | None: None while there is no answer (or no request); then, once, True if the
                player is logged in, False with a message (and the password cleared) otherwise.
        """
        result = self._result
        if not self._sending or result is None:
            return None
        self._sending = False
        self._result = None
        if result is not AuthResult.OK:
            self.message = _MESSAGES[result]
            self.password = ""
            return False
        self.message = LoginMessage.NONE
        return True

    def _value(self) -> str:
        """The text of the focused field."""
        return self.pseudo if self.focused is LoginField.PSEUDO else self.password

    def _set_value(self, value: str) -> None:
        """Change the text of the focused field."""
        if self.focused is LoginField.PSEUDO:
            self.pseudo = value
        else:
            self.password = value
