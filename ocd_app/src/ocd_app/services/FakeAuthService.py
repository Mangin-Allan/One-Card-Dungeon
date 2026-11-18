from ocd_app.services.AuthResult import AuthResult
from ocd_app.services.IAuthService import IAuthService


class FakeAuthService(IAuthService):
    """
    Accounts kept in memory until the API exists, with the account "testplayer" / "testmdp".

    Development only: the accounts are lost when the game closes and the passwords are kept as typed.
    """

    def __init__(self) -> None:
        """Create the service with the test account."""
        super().__init__()
        self._accounts: dict[str, str] = {"testplayer": "testmdp"}

    def login(self, pseudo: str, password: str) -> AuthResult:
        """Check the pseudo and the password against the accounts in memory."""
        if self._accounts.get(pseudo) == password:
            self.session.player = pseudo
            return AuthResult.OK
        return AuthResult.WRONG_CREDENTIALS

    def register(self, pseudo: str, password: str) -> AuthResult:
        """Add the account in memory, unless the pseudo is taken."""
        if pseudo in self._accounts:
            return AuthResult.PSEUDO_TAKEN
        self._accounts[pseudo] = password
        self.session.player = pseudo
        return AuthResult.OK
