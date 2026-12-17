"""Send JSON requests to the REST API."""

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import OpenerDirector, ProxyHandler, Request, build_opener

from ocd_app.services.Config import Config


class ApiClient:
    """
    Send JSON to the API and read its JSON answer, shared by the services that talk to it.

    Attributes:
        base_url (str): The address of the API, without a trailing slash.
        TIMEOUT (float): How long to wait for the API, in seconds.

    Methods:
        request(self, method: str, path: str, body: object = None, token: str | None = None) -> tuple[int, Any]:
            Send a request and return its status and JSON answer.
    """

    TIMEOUT: float = 15.0  # a login hashes the password (Argon2): a few seconds on the deployed API

    def __init__(self, base_url: str = Config.API_URL) -> None:
        """
        Create the client.

        Args:
            base_url (str): The address of the API (Config.API_URL by default).
        """
        self.base_url = base_url.rstrip("/")
        # The proxy of the IUT doesn't reach this computer: a local API is called directly.
        local = urlsplit(self.base_url).hostname in ("localhost", "127.0.0.1")
        self._opener: OpenerDirector = build_opener(ProxyHandler({})) if local else build_opener()

    def request(self, method: str, path: str, body: object = None, token: str | None = None) -> tuple[int, Any]:
        """
        Send a request to the API.

        Args:
            method (str): The HTTP method, for example "POST".
            path (str): The route, for example "/auth/token".
            body (object): Sent as JSON when not None (a GET can have one, like the save list).
            token (str | None): Sent in the Authorization header when not None.

        Returns:
            tuple[int, Any]: The HTTP status and the JSON answer (None for an error),
                or (0, None) if the API can't be reached.
        """
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            with self._opener.open(request, timeout=self.TIMEOUT) as response:
                if response.status == 204:
                    return response.status, None
                return response.status, json.load(response)
        except HTTPError as error:
            return error.code, None
        except (URLError, OSError, ValueError):
            return 0, None
