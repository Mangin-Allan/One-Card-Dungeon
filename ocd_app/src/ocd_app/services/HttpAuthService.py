"""Log in and register the players through the REST API."""

import threading
from typing import Any

from ocd_app.services.ApiClient import ApiClient
from ocd_app.services.AuthResult import AuthResult
from ocd_app.shared.IAuthService import IAuthService


class HttpAuthService(IAuthService):
    """
    The accounts kept by the API: POST /auth/token to log in, POST /auth/register to register.

    The login gives a short access token, sent with every request, and a long refresh token.
    When the API refuses the access token (expired), POST /auth/refresh exchanges the refresh
    token for new tokens, and the request is sent again: the session lasts while the game is
    played. POST /auth/logout ends the session when the game is closed.

    Attributes:
        session (Session): Who is logged in, given the pseudo and the token when a login or a registration is OK.
        client (ApiClient): Sends the requests.

    Methods:
        login(self, pseudo: str, password: str) -> AuthResult:
            Ask the API for a token.
        register(self, pseudo: str, password: str) -> AuthResult:
            Create the account through the API, then log in.
        refresh(self) -> bool:
            Exchange the refresh token for new tokens.
        logout(self) -> None:
            End the session in the API.
    """

    def __init__(self, client: ApiClient | None = None) -> None:
        """
        Create the service with nobody logged in.

        Args:
            client (ApiClient | None): Sends the requests (to Config.API_URL if not given).
        """
        super().__init__()
        self.client = ApiClient() if client is None else client
        self._refresh_lock = threading.Lock()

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
            self.session.is_admin = body.get("is_admin") is True
            self._keep_tokens(body)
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

    def refresh(self, failed_token: str | None = None) -> bool:
        """
        Exchange the refresh token for new tokens, when the access token has expired.

        The refresh token is used once: the API gives a new one with the new access token.
        One renewal at a time (the autosave sends its requests from another thread): a request
        refused with a token already renewed by another one is just sent again, with the new token,
        instead of sending the used refresh token, which would end the session.

        Args:
            failed_token (str | None): The access token the API refused.

        Returns:
            bool: True if the tokens are renewed. False if the API refuses the refresh token
                (the session ends: back to the login screen) or can't be reached.
        """
        with self._refresh_lock:
            token = self.session.token
            if failed_token is not None and token is not None and token != failed_token:
                return True
            refresh_token = self.session.refresh_token
            if refresh_token is None:
                self.expire()
                return False
            status, body = self.client.request("POST", "/auth/refresh", {"refresh_token": refresh_token})
            if status == 200:
                self._keep_tokens(body)
                return True
            if status in (401, 422):
                self.expire()
            return False

    def logout(self) -> None:
        """End the session in the API: its refresh token can no longer give tokens."""
        if self.session.refresh_token is not None:
            self.client.request("POST", "/auth/logout", {"refresh_token": self.session.refresh_token})
        super().logout()

    def _keep_tokens(self, body: Any) -> None:
        """Keep the tokens given by the API."""
        self.session.token = str(body["access_token"])
        self.session.refresh_token = str(body["refresh_token"])
