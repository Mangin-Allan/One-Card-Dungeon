"""Log in and register the players. The real service will call the API, which keeps the accounts in its database."""

from abc import ABC, abstractmethod

from ocd_app.services.AuthResult import AuthResult


class IAuthService(ABC):
    """
    Check and create the accounts of the players.

    Methods:
        login(self, pseudo: str, password: str) -> AuthResult:
            Check the pseudo and the password of an account (OK or WRONG_CREDENTIALS).
        register(self, pseudo: str, password: str) -> AuthResult:
            Create an account (OK or PSEUDO_TAKEN).
    """

    @abstractmethod
    def login(self, pseudo: str, password: str) -> AuthResult:
        """Check the pseudo and the password of an account."""

    @abstractmethod
    def register(self, pseudo: str, password: str) -> AuthResult:
        """Create an account."""
