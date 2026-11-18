"""Log in and register the players. The real service will call the API, which keeps the accounts in its database."""

from abc import ABC, abstractmethod
from typing import ClassVar

from ocd_app.services.AuthResult import AuthResult
from ocd_app.services.Session import Session


class IAuthService(ABC):
    """
    Check and create the accounts of the players, through one shared instance that keeps the session.

    Attributes:
        session (Session): Who is logged in, given the pseudo when a login or a registration is OK.

    Methods:
        instance(cls) -> IAuthService:
            The shared service.
        login(self, pseudo: str, password: str) -> AuthResult:
            Check the pseudo and the password of an account (OK or WRONG_CREDENTIALS).
        register(self, pseudo: str, password: str) -> AuthResult:
            Create an account (OK or PSEUDO_TAKEN).
    """

    _instance: ClassVar["IAuthService | None"] = None

    def __init__(self) -> None:
        """Create the service with nobody logged in."""
        self.session = Session()

    @classmethod
    def instance(cls) -> "IAuthService":
        """
        Get the shared service, created on the first call.

        Returns:
            IAuthService: The shared service.
        """
        if IAuthService._instance is None:
            # the fake service until the API exists
            from ocd_app.services.FakeAuthService import FakeAuthService

            IAuthService._instance = FakeAuthService()
        return IAuthService._instance

    @abstractmethod
    def login(self, pseudo: str, password: str) -> AuthResult:
        """
        Check the pseudo and the password of an account, and open the session if OK.

        Args:
            pseudo (str): The pseudo of the account.
            password (str): The password typed by the player.

        Returns:
            AuthResult: OK, or WRONG_CREDENTIALS if the pseudo or the password is wrong.
        """

    @abstractmethod
    def register(self, pseudo: str, password: str) -> AuthResult:
        """
        Create an account, and open the session if OK.

        Args:
            pseudo (str): The pseudo of the new account.
            password (str): The password of the new account.

        Returns:
            AuthResult: OK, or PSEUDO_TAKEN if an account already has this pseudo.
        """
