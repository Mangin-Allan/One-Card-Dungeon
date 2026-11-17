"""State of the Login / Register screen, independent from pygame."""

from enum import Enum

from ocd_app.services.AuthService import AuthResult, IAuthService
from ocd_app.services.Session import Session


class AuthMode(Enum):
    """Whether the screen logs in an account or creates one. The value is the title of the screen."""

    LOGIN = "LOGIN"
    REGISTER = "REGISTER"


class LoginField(Enum):
    """The text fields of the screen."""

    PSEUDO = "pseudo"
    PASSWORD = "password"


class LoginAction(Enum):
    """What the view has to do after an action."""

    NONE = "none"
    LOGGED_IN = "logged_in"
    SKIP = "skip"


_MESSAGES: dict[AuthResult, str] = {
    AuthResult.WRONG_CREDENTIALS: "WRONG PSEUDO OR PASSWORD",
    AuthResult.PSEUDO_TAKEN: "PSEUDO ALREADY TAKEN",
}


class LoginViewModel:
    """
    The pseudo and the password typed by the player, and what happens when they are sent.

    Attributes:
        MAX_LENGTH (int): The maximum number of characters of a field.
        auth (IAuthService): Where the accounts are checked and created.
        session (Session): Opened with the pseudo when the player is logged in.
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
        submit(self) -> LoginAction:
            Send the pseudo and the password.
        skip(self) -> LoginAction:
            Play without an account.
    """

    MAX_LENGTH: int = 16

    def __init__(self, auth: IAuthService, session: Session) -> None:
        """
        Create an empty login form.

        Args:
            auth (IAuthService): Where the accounts are checked and created.
            session (Session): Opened with the pseudo when the player is logged in.
        """
        self.auth = auth
        self.session = session
        self.mode = AuthMode.LOGIN
        self.focused = LoginField.PSEUDO
        self.pseudo = ""
        self.password = ""
        self.message = ""

    @property
    def password_display(self) -> str:
        """The password hidden behind stars."""
        return "*" * len(self.password)

    def focus(self, field: LoginField) -> bool:
        """
        Choose the field that receives the text.

        Returns:
            bool: True if the focus changed.
        """
        if field is self.focused:
            return False
        self.focused = field
        return True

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
        added = "".join(char for char in text if char.isprintable())
        new_value = (current + added)[: self.MAX_LENGTH]
        if new_value == current:
            return False
        self._set_value(new_value)
        return True

    def erase(self) -> bool:
        """
        Remove the last character of the focused field.

        Returns:
            bool: True if a character was removed.
        """
        current = self._value()
        if not current:
            return False
        self._set_value(current[:-1])
        return True

    def toggle_mode(self) -> None:
        """Switch between login and registration, and clear the message."""
        self.mode = AuthMode.REGISTER if self.mode is AuthMode.LOGIN else AuthMode.LOGIN
        self.message = ""

    def submit(self) -> LoginAction:
        """
        Send the pseudo and the password to log in or to register.

        Returns:
            LoginAction: LOGGED_IN when the session is open, NONE with a message otherwise.
        """
        if not self.pseudo or not self.password:
            self.message = "PSEUDO AND PASSWORD REQUIRED"
            return LoginAction.NONE
        if self.mode is AuthMode.LOGIN:
            result = self.auth.login(self.pseudo, self.password)
        else:
            result = self.auth.register(self.pseudo, self.password)
        if result is not AuthResult.OK:
            self.message = _MESSAGES[result]
            self.password = ""
            return LoginAction.NONE
        self.message = ""
        self.session.login(self.pseudo)
        return LoginAction.LOGGED_IN

    def skip(self) -> LoginAction:
        """
        Play without an account.

        Returns:
            LoginAction: SKIP.
        """
        return LoginAction.SKIP

    def _value(self) -> str:
        """The text of the focused field."""
        return self.pseudo if self.focused is LoginField.PSEUDO else self.password

    def _set_value(self, value: str) -> None:
        """Change the text of the focused field."""
        if self.focused is LoginField.PSEUDO:
            self.pseudo = value
        else:
            self.password = value
