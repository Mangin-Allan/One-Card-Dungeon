"""Log in and register the players. The real service will call the API, which keeps the accounts in its database."""

from abc import ABC, abstractmethod
from enum import Enum


class AuthResult(Enum):
    """The answer of the server to a login or a registration."""

    OK = "ok"
    WRONG_CREDENTIALS = "wrong_credentials"
    PSEUDO_TAKEN = "pseudo_taken"


class IAuthService(ABC):
    """
    Check and create the accounts of the players.

    Methods:
        login(self, pseudo: str, password: str) -> AuthResult:
            Check the pseudo and the password of an account.
        register(self, pseudo: str, password: str) -> AuthResult:
            Create an account.
    """

    @abstractmethod
    def login(self, pseudo: str, password: str) -> AuthResult:
        """
        Check the pseudo and the password of an account.

        Args:
            pseudo (str): The name of the player.
            password (str): The password typed by the player.

        Returns:
            AuthResult: OK, or WRONG_CREDENTIALS.
        """

    @abstractmethod
    def register(self, pseudo: str, password: str) -> AuthResult:
        """
        Create an account.

        Args:
            pseudo (str): The name chosen by the player.
            password (str): The password chosen by the player.

        Returns:
            AuthResult: OK, or PSEUDO_TAKEN.
        """


class FakeAuthService(IAuthService):
    """
    Accounts kept in memory, until the API exists. The account "testplayer" / "testmdp" is always there.

    The accounts are lost when the game is closed, and the passwords are kept as typed:
    only for development, the API will store hashed passwords.
    """

    TEST_PSEUDO: str = "testplayer"
    TEST_PASSWORD: str = "testmdp"

    def __init__(self) -> None:
        """Create the service with the test account."""
        self._accounts: dict[str, str] = {self.TEST_PSEUDO: self.TEST_PASSWORD}

    def login(self, pseudo: str, password: str) -> AuthResult:
        """Check the pseudo and the password against the accounts in memory."""
        if self._accounts.get(pseudo) == password:
            return AuthResult.OK
        return AuthResult.WRONG_CREDENTIALS

    def register(self, pseudo: str, password: str) -> AuthResult:
        """Add the account in memory, unless the pseudo is taken."""
        if pseudo in self._accounts:
            return AuthResult.PSEUDO_TAKEN
        self._accounts[pseudo] = password
        return AuthResult.OK
