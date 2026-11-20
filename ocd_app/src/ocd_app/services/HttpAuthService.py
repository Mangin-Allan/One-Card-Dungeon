"""Log in and register the players through the REST API."""

import json
from typing import Any, cast
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import OpenerDirector, ProxyHandler, Request, build_opener

from ocd_app.services.AuthResult import AuthResult
from ocd_app.services.Config import Config
from ocd_app.services.IAuthService import IAuthService


class HttpAuthService(IAuthService):
    """
    The accounts kept by the API: POST /auth/token to log in, POST /auth/register to register.

    Attributes:
        session (Session): Who is logged in, given the pseudo and the token when a login or a registration is OK.
        base_url (str): The address of the API, without a trailing slash.
        TIMEOUT (float): How long to wait for the API, in seconds.

    Methods:
        login(self, pseudo: str, password: str) -> AuthResult:
            Ask the API for a token.
        register(self, pseudo: str, password: str) -> AuthResult:
            Create the account through the API, then log in.
    """

    TIMEOUT: float = 5.0

    def __init__(self, base_url: str = Config.API_URL) -> None:
        """
        Create the service with nobody logged in.

        Args:
            base_url (str): The address of the API (Config.API_URL by default).
        """
        super().__init__()
        self.base_url = base_url.rstrip("/")
        # The proxy of the IUT doesn't reach this computer: a local API is called directly.
        local = urlsplit(self.base_url).hostname in ("localhost", "127.0.0.1")
        self._opener: OpenerDirector = build_opener(ProxyHandler({})) if local else build_opener()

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
        status, body = self._post("/auth/token", {"username": pseudo, "password": password})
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
        status, _ = self._post("/auth/register", {"username": pseudo, "password": password})
        if status == 409:
            return AuthResult.PSEUDO_TAKEN
        if status == 422:
            return AuthResult.INVALID_PSEUDO
        if status != 201:
            return AuthResult.SERVER_UNREACHABLE
        return self.login(pseudo, password)

    def _post(self, path: str, data: dict[str, str]) -> tuple[int, dict[str, Any]]:
        """
        Send a JSON body to the API.

        Args:
            path (str): The route, for example "/auth/token".
            data (dict[str, str]): The body, sent as JSON.

        Returns:
            tuple[int, dict[str, Any]]: The HTTP status and the JSON answer,
                or (0, {}) if the API can't be reached.
        """
        request = Request(
            self.base_url + path,
            data=json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=self.TIMEOUT) as response:
                return response.status, cast(dict[str, Any], json.load(response))
        except HTTPError as error:
            return error.code, {}
        except (URLError, OSError, ValueError):
            return 0, {}
