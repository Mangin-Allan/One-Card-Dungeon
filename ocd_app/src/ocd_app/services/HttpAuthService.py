"""Log in and register the players through the REST API."""

from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar

from ocd_app.services.ApiClient import ApiClient
from ocd_app.services.AuthResult import AuthResult
from ocd_app.shared.IAuthService import IAuthService


class HttpAuthService(IAuthService):
    """
    The accounts kept by the API: POST /auth/token to log in, POST /auth/register to register,
    POST /auth/refresh to renew the token before it expires (the session lasts while the game is played).

    Attributes:
        session (Session): Who is logged in, given the pseudo and the token when a login or a registration is OK.
        client (ApiClient): Sends the requests.
        RENEW_BEFORE (ClassVar[timedelta]): How long before its expiry the token is renewed.

    Methods:
        login(self, pseudo: str, password: str) -> AuthResult:
            Ask the API for a token.
        register(self, pseudo: str, password: str) -> AuthResult:
            Create the account through the API, then log in.
        token(self) -> str | None:
            The token of the session, renewed first when it expires soon.
    """

    RENEW_BEFORE: ClassVar[timedelta] = timedelta(hours=1)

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
            self._keep_token(body)
            self.session.expired = False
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

    def token(self) -> str | None:
        """
        The token of the session, renewed first when it expires in less than RENEW_BEFORE.

        If the API can't be reached, the current token is kept while it is valid.

        Returns:
            str | None: The token, or None if nobody is logged in or the session has expired.
        """
        token, expires_at = self.session.token, self.session.expires_at
        if token is None or expires_at is None:
            return token
        now = datetime.now(UTC)
        if now >= expires_at:
            self.expire()
            return None
        if expires_at - now < self.RENEW_BEFORE:
            status, body = self.client.request("POST", "/auth/refresh", token=token)
            if status == 200:
                self._keep_token(body)
            elif status == 401:
                self.expire()
        return self.session.token

    def _keep_token(self, body: Any) -> None:
        """Keep the token given by the API, and when it expires."""
        self.session.token = str(body["access_token"])
        self.session.expires_at = datetime.now(UTC) + timedelta(seconds=int(body["expires_in"]))
