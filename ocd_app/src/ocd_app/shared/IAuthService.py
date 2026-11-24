"""Log in and register the players, through the API which keeps the accounts in its database."""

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
            Check the pseudo and the password of an account (OK, WRONG_CREDENTIALS or SERVER_UNREACHABLE).
        register(self, pseudo: str, password: str) -> AuthResult:
            Create an account (OK, PSEUDO_TAKEN, INVALID_PSEUDO or SERVER_UNREACHABLE).
        token(self) -> str | None:
            The token to send with a request, None if there is none (renewed in time by the API service).
        expire(self) -> None:
            End the session whose token is no longer accepted: the game goes back to the login screen.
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
            from ocd_app.services.HttpAuthService import HttpAuthService

            IAuthService._instance = HttpAuthService()
        return IAuthService._instance

    @abstractmethod
    def login(self, pseudo: str, password: str) -> AuthResult:
        """
        Check the pseudo and the password of an account, and open the session if OK.

        Args:
            pseudo (str): The pseudo of the account.
            password (str): The password typed by the player.

        Returns:
            AuthResult: OK, WRONG_CREDENTIALS if the pseudo or the password is wrong,
                or SERVER_UNREACHABLE if the API can't be reached.
        """

    @abstractmethod
    def register(self, pseudo: str, password: str) -> AuthResult:
        """
        Create an account, and open the session if OK.

        Args:
            pseudo (str): The pseudo of the new account.
            password (str): The password of the new account.

        Returns:
            AuthResult: OK, PSEUDO_TAKEN if an account already has this pseudo, INVALID_PSEUDO
                if the API refuses it, or SERVER_UNREACHABLE if the API can't be reached.
        """

    def token(self) -> str | None:
        """
        The token to send with a request.

        Returns:
            str | None: The token of the session, None if nobody is logged in or the session has expired.
        """
        return self.session.token

    def expire(self) -> None:
        """End the session whose token is no longer accepted: the game goes back to the login screen."""
        self.session.token = None
        self.session.expires_at = None
        self.session.renew_at = None
        self.session.expired = True
