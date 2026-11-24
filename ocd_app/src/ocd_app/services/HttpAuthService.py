"""Log in and register the players through the REST API."""

from datetime import UTC, datetime, timedelta
from typing import Any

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

    Methods:
        login(self, pseudo: str, password: str) -> AuthResult:
            Ask the API for a token.
        register(self, pseudo: str, password: str) -> AuthResult:
            Create the account through the API, then log in.
        token(self) -> str | None:
            The token of the session, renewed first when it expires soon.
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
        The token of the session, renewed first once half of its lifetime has passed.

        Renewing at half of the lifetime given by the API (expires_in) needs no delay of its own,
        and follows the API if it changes the lifetime. If the API can't be reached, the current
        token is kept while it is valid.

        Returns:
            str | None: The token, or None if nobody is logged in or the session has expired.
        """
        token, expires_at, renew_at = self.session.token, self.session.expires_at, self.session.renew_at
        if token is None or expires_at is None or renew_at is None:
            return token
        now = datetime.now(UTC)
        if now >= expires_at:
            self.expire()
            return None
        if now >= renew_at:
            status, body = self.client.request("POST", "/auth/refresh", token=token)
            if status == 200:
                self._keep_token(body)
            elif status == 401:
                self.expire()
        return self.session.token

    def _keep_token(self, body: Any) -> None:
        """Keep the token given by the API, when it expires, and when to renew it (half of its lifetime)."""
        lifetime = timedelta(seconds=int(body["expires_in"]))
        now = datetime.now(UTC)
        self.session.token = str(body["access_token"])
        self.session.expires_at = now + lifetime
        self.session.renew_at = now + lifetime / 2
