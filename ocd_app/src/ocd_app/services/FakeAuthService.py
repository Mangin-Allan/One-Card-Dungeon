"""Accounts kept in memory, to log in and register until the API exists."""

from ocd_app.services.AuthResult import AuthResult
from ocd_app.services.IAuthService import IAuthService


class FakeAuthService(IAuthService):
    """
    Accounts kept in memory until the API exists, with the account "testplayer" / "testmdp".

    Development only: the accounts are lost when the game closes and the passwords are kept as typed.

    Attributes:
        session (Session): Who is logged in, given the pseudo when a login or a registration is OK.

    Methods:
        login(self, pseudo: str, password: str) -> AuthResult:
            Check the pseudo and the password against the accounts in memory.
        register(self, pseudo: str, password: str) -> AuthResult:
            Add an account in memory, unless the pseudo is taken.
    """

    def __init__(self) -> None:
        """Create the service with the test account."""
        super().__init__()
        self._accounts: dict[str, str] = {"testplayer": "testmdp"}

    def login(self, pseudo: str, password: str) -> AuthResult:
        """
        Check the pseudo and the password against the accounts in memory, and open the session if OK.

        Args:
            pseudo (str): The pseudo of the account.
            password (str): The password typed by the player.

        Returns:
            AuthResult: OK, or WRONG_CREDENTIALS if the pseudo or the password is wrong.
        """
        if self._accounts.get(pseudo) == password:
            self.session.player = pseudo
            return AuthResult.OK
        return AuthResult.WRONG_CREDENTIALS

    def register(self, pseudo: str, password: str) -> AuthResult:
        """
        Add the account in memory, unless the pseudo is taken, and open the session if OK.

        Args:
            pseudo (str): The pseudo of the new account.
            password (str): The password of the new account.

        Returns:
            AuthResult: OK, or PSEUDO_TAKEN if an account already has this pseudo.
        """
        if pseudo in self._accounts:
            return AuthResult.PSEUDO_TAKEN
        self._accounts[pseudo] = password
        self.session.player = pseudo
        return AuthResult.OK
