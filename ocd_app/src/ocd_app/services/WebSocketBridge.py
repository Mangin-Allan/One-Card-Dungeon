import logging
import queue
import threading
from collections.abc import Callable
from typing import Any, Protocol, cast
from urllib.parse import urlparse

import requests
from ocd_app.shared.IAuthService import IAuthService
from socketio.client import Client
from socketio.exceptions import ConnectionError as SioConnectionError
from socketio.exceptions import TimeoutError as SioTimeoutError


class _SocketIOClientProtocol(Protocol):
    connected: bool

    def on(
        self,
        event: str,
        handler: Callable[..., Any] | None = None,
        namespace: str | None = None,
    ) -> Any: ...

    def connect(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        auth: dict[str, Any] | Callable[[], dict[str, Any]] | None = None,
        transports: list[str] | None = None,
        namespaces: list[str] | None = None,
        socketio_path: str = "socket.io",
        wait: bool = True,
        wait_timeout: int = 1,
        retry: bool = False,
    ) -> None: ...

    def emit(
        self,
        event: str,
        data: Any = None,
        namespace: str | None = None,
        callback: Callable[..., Any] | None = None,
    ) -> None: ...

    def call(
        self,
        event: str,
        data: Any = None,
        namespace: str | None = None,
        timeout: float = 60,
    ) -> Any: ...

    def wait(self) -> None: ...
    def disconnect(self) -> None: ...

# Shown in the terminal of the game (WARNING and above, without any logging configuration).
logger = logging.getLogger(__name__)


class WebSocketBridge:
    """
    Pont réseau Socket.IO exécuté dans un thread dédié sans bloquer la boucle Pygame.

    With an auth service, the access token of the session is added to `auth` at each connection
    (reconnections too), so the game server gets the current token, not the one of the start.
    When the server refuses the connection (expired token), the token is renewed with
    `IAuthService.refresh`, like a request refused by the API: the next connection sends it,
    and a first connection refused is tried once again.

    With `reconnection`, a cut connection (network, proxy) is opened again by Socket.IO, at most
    `reconnection_attempts` times (0: no limit): `on_disconnect` tells it is cut, `on_connect`
    that it is back, and `on_closed` that it is over for good (first connection failed, or no
    reconnection left, or closed).
    """

    def __init__(
        self,
        base_url: str,
        auth: dict[str, Any],
        on_message: Callable[[dict[str, Any]], None] | None = None,
        on_disconnect: Callable[[], None] | None = None,
        reconnection: bool = True,
        auth_service: IAuthService | None = None,
        on_connect: Callable[[], None] | None = None,
        on_closed: Callable[[], None] | None = None,
        reconnection_attempts: int = 0,
    ) -> None:
        normalized = base_url.replace("wss://", "https://").replace("ws://", "http://")
        self.base_url = normalized.rstrip("/")
        self.auth = auth
        self.auth_service = auth_service
        self._sent_token: str | None = None
        self.on_message = on_message
        self.on_disconnect = on_disconnect
        self.on_connect = on_connect
        self.on_closed = on_closed
        self.incoming: queue.Queue[dict[str, Any]] = queue.Queue()
        self._ready = threading.Event()

        # Désactive le proxy système
        http_session = requests.Session()
        http_session.trust_env = False

        self.sio: _SocketIOClientProtocol = cast(
            _SocketIOClientProtocol,
            Client(
                reconnection=reconnection,
                reconnection_attempts=reconnection_attempts,
                http_session=http_session,
                logger=False,
                engineio_logger=False,
            ),
        )

        self.sio.on("server_message", self._handle_server_message)
        self.sio.on("connect", self._handle_connect)
        self.sio.on("disconnect", self._handle_disconnect)
        self.sio.on("connect_error", self._handle_connect_error)

    def _handle_server_message(self, msg: dict[str, Any]) -> None:
        self.incoming.put(msg)
        if self.on_message:
            self.on_message(msg)

    def _handle_disconnect(self, *reason: Any) -> None:
        logger.warning("connection to %s cut: %s", self.base_url, reason[0] if reason else "unknown reason")
        if self.on_disconnect:
            self.on_disconnect()

    def _connection_auth(self) -> dict[str, Any]:
        """The data sent at each connection, with the current access token of the session."""
        if self.auth_service is None:
            return self.auth
        self._sent_token = self.auth_service.token()
        return {**self.auth, "token": self._sent_token or ""}

    def _handle_connect_error(self, data: Any = None) -> None:
        """
        The connection failed. Refused by the server (a dict from it, not a network error):
        the token may have expired, it is renewed for the next connection.
        """
        if self.auth_service is not None and isinstance(data, dict):
            self.auth_service.refresh(self._sent_token)

    def _handle_connect(self) -> None:
        self._ready.set()
        if self.on_connect:
            self.on_connect()

    def _compute_origin_and_path(self) -> tuple[str, str]:
        parsed = urlparse(self.base_url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        subpath = parsed.path.rstrip("/")
        socketio_path = f"{subpath}/socket.io" if subpath else "/socket.io"
        return origin, socketio_path

    @property
    def is_connected(self) -> bool:
        return bool(self.sio.connected)

    def start(self) -> None:
        thread = threading.Thread(target=self._run, daemon=True)
        thread.start()

    def _connect(self) -> None:
        origin, socketio_path = self._compute_origin_and_path()
        self.sio.connect(
            origin,
            socketio_path=socketio_path,
            auth=self._connection_auth,
            transports=["websocket", "polling"],
        )

    def _run(self) -> None:
        try:
            self._connect()
        except SioConnectionError:
            # Refused with an expired token, renewed meanwhile (connect_error): once again.
            renewed = self.auth_service is not None and self.auth_service.token() not in (None, self._sent_token)
            if not renewed:
                self._closed("first connection failed")
                return
            try:
                self._connect()
            except SioConnectionError:
                self._closed("first connection failed")
                return
        self.sio.wait()  # returns once the connection is over: closed, or no reconnection left
        self._closed("connection over")

    def _closed(self, why: str) -> None:
        """The connection is over for good: tell it (on_closed)."""
        logger.warning("connection to %s: %s", self.base_url, why)
        self._ready.set()
        if self.on_closed:
            self.on_closed()

    def send(self, payload: dict[str, Any]) -> None:
        if self.sio.connected:
            self.sio.emit("client_message", payload)

    def send_and_wait(self, payload: dict[str, Any], timeout: float = 2.0) -> bool:
        """
        Send a message and wait until the server got it (its acknowledgement), at most `timeout`.

        `send` only queues the message, sent later by the thread of Socket.IO: a connection
        closed right after loses it. A last message (LEAVE) goes this way.

        Returns:
            bool: True if the server got it, False if not connected or no answer in time.
        """
        if not self.sio.connected:
            return False
        try:
            self.sio.call("client_message", payload, timeout=timeout)
        except SioTimeoutError:
            logger.warning("%s: no answer of the server to %s", self.base_url, payload)
            return False
        return True

    def close(self) -> None:
        if self.sio.connected:
            self.sio.disconnect()