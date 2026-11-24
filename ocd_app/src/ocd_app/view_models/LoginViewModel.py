"""State of the Login / Register screen, independent from pygame."""

from ocd_app.services.AuthResult import AuthResult
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.view_models.AuthMode import AuthMode
from ocd_app.view_models.LoginField import LoginField

_MESSAGES: dict[AuthResult, str] = {
    AuthResult.WRONG_CREDENTIALS: "WRONG PSEUDO OR PASSWORD",
    AuthResult.PSEUDO_TAKEN: "PSEUDO ALREADY TAKEN",
    AuthResult.INVALID_PSEUDO: "NO _ IN THE PSEUDO",
    AuthResult.SERVER_UNREACHABLE: "SERVER UNREACHABLE",
}


class LoginViewModel:
    """
    The pseudo and the password typed by the player, and what happens when they are sent.

    Attributes:
        MAX_LENGTH (int): The maximum number of characters of a field.
        auth (IAuthService): Where the accounts are checked and created, and the session kept.
        mode (AuthMode): Login or registration.
        focused (LoginField): The field that receives the typed text.
        pseudo (str): The typed pseudo.
        password (str): The typed password.
        message (str): The last error, empty if none.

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
        submit(self) -> bool:
            Send the pseudo and the password.
    """

    MAX_LENGTH: int = 16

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
        self.message = ""
        if self.auth.session.expired:
            self.auth.session.expired = False
            self.message = "SESSION EXPIRED, LOG IN AGAIN"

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
        Add text to the focused field, without control characters and up to MAX_LENGTH.

        Args:
            text (str): The typed text.

        Returns:
            bool: True if the field changed.
        """
        current = self._value()
        new_value = (current + "".join(char for char in text if char.isprintable()))[: self.MAX_LENGTH]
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
        self.message = ""

    def submit(self) -> bool:
        """
        Send the pseudo and the password to log in or to register.

        Returns:
            bool: True when the player is logged in, False with a message otherwise.
        """
        if not self.pseudo or not self.password:
            self.message = "PSEUDO AND PASSWORD REQUIRED"
            return False
        send = self.auth.login if self.mode is AuthMode.LOGIN else self.auth.register
        result = send(self.pseudo, self.password)
        if result is not AuthResult.OK:
            self.message = _MESSAGES[result]
            self.password = ""
            return False
        self.message = ""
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
