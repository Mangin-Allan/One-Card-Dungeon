"""Log in and register the players through the REST API."""

from ocd_app.services.ApiClient import ApiClient
from ocd_app.services.AuthResult import AuthResult
from ocd_app.services.IAuthService import IAuthService


class HttpAuthService(IAuthService):
    """
    The accounts kept by the API: POST /auth/token to log in, POST /auth/register to register.

    Attributes:
        session (Session): Who is logged in, given the pseudo and the token when a login or a registration is OK.
        client (ApiClient): Sends the requests.

    Methods:
        login(self, pseudo: str, password: str) -> AuthResult:
            Ask the API for a token.
        register(self, pseudo: str, password: str) -> AuthResult:
            Create the account through the API, then log in.
    """

    def __init__(self, client: ApiClient | None = None) -> None:
        """
        Create the service with nobody logged in.

        Args:
            client (ApiClient | None): Sends the requests (to Config.API_URL if not given).
        """
        super().__init__()
        self.client = ApiClient() if client is None else client

    def login(self, pseudo: str, password: str) -> AuthResult:
        """
        Ask the API for a token, and open the session if OK.

        Args:
            pseudo (str): The pseudo of the account.
            password (str): The password typed by the player.

        Returns:
            AuthResult: OK, WRONG_CREDENTIALS if the pseudo or the password is wrong,
                or SERVER_UNREACHABLE if the API can't be reached.
        """
        status, body = self.client.request("POST", "/auth/token", {"username": pseudo, "password": password})
        if status == 200:
            self.session.player = pseudo
            self.session.token = str(body["access_token"])
            return AuthResult.OK
        if status in (401, 422):
            return AuthResult.WRONG_CREDENTIALS
        return AuthResult.SERVER_UNREACHABLE

    def register(self, pseudo: str, password: str) -> AuthResult:
        """
        Create the account through the API, then log in to open the session.

        Args:
            pseudo (str): The pseudo of the new account.
            password (str): The password of the new account.

        Returns:
            AuthResult: OK, PSEUDO_TAKEN if an account already has this pseudo, INVALID_PSEUDO
                if the API refuses it, or SERVER_UNREACHABLE if the API can't be reached.
        """
        status, _ = self.client.request("POST", "/auth/register", {"username": pseudo, "password": password})
        if status == 409:
            return AuthResult.PSEUDO_TAKEN
        if status == 422:
            return AuthResult.INVALID_PSEUDO
        if status != 201:
            return AuthResult.SERVER_UNREACHABLE
        return self.login(pseudo, password)
