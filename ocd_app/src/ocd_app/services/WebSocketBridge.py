import queue
import threading
from collections.abc import Callable
from typing import Any, Protocol, cast
from urllib.parse import urlparse

import requests
from socketio.client import Client
from socketio.exceptions import ConnectionError as SioConnectionError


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
        auth: dict[str, Any] | None = None,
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

    def wait(self) -> None: ...
    def disconnect(self) -> None: ...

class WebSocketBridge:
    """Pont réseau Socket.IO exécuté dans un thread dédié sans bloquer la boucle Pygame."""

    def __init__(
        self,
        base_url: str,
        auth: dict[str, Any],
        on_message: Callable[[dict[str, Any]], None] | None = None,
        on_disconnect: Callable[[], None] | None = None,
        reconnection: bool = True,
    ) -> None:
        normalized = base_url.replace("wss://", "https://").replace("ws://", "http://")
        self.base_url = normalized.rstrip("/")
        self.auth = auth
        self.on_message = on_message
        self.on_disconnect = on_disconnect
        self.incoming: queue.Queue[dict[str, Any]] = queue.Queue()
        self._ready = threading.Event()

        # Désactive le proxy système
        http_session = requests.Session()
        http_session.trust_env = False

        self.sio: _SocketIOClientProtocol = cast(
            _SocketIOClientProtocol,
            Client(
                reconnection=reconnection,
                http_session=http_session,
                logger=False,
                engineio_logger=False,
            ),
        )

        self.sio.on("server_message", self._handle_server_message)
        self.sio.on("connect", self._handle_connect)
        self.sio.on("disconnect", self._handle_disconnect)

    def _handle_server_message(self, msg: dict[str, Any]) -> None:
        self.incoming.put(msg)
        if self.on_message:
            self.on_message(msg)

    def _handle_disconnect(self, *_reason: Any) -> None:
        if self.on_disconnect:
            self.on_disconnect()

    def _handle_connect(self) -> None:
        self._ready.set() 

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

    def _run(self) -> None:
        origin, socketio_path = self._compute_origin_and_path()
        try:
            self.sio.connect(
                origin,
                socketio_path=socketio_path,
                auth=self.auth,
                transports=["websocket", "polling"],
            )
            self.sio.wait()
        except SioConnectionError:
            self._ready.set()

    def send(self, payload: dict[str, Any]) -> None:
        if self.sio.connected:
            self.sio.emit("client_message", payload)

    def close(self) -> None:
        if self.sio.connected:
            self.sio.disconnect()