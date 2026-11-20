import asyncio
import json
import queue
import threading
from collections.abc import Callable
from typing import Any

import websockets


class WebSocketBridge:
    """Exécute un client WebSocket dans un thread dédié sans bloquer la boucle Pygame."""

    def __init__(self, uri: str, on_message: Callable[[dict[str, Any]], None] | None = None) -> None:
        self.uri = uri
        self.on_message = on_message
        self.incoming: queue.Queue[dict[str, Any]] = queue.Queue()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._ws = None
        self._ready = threading.Event()

    def start(self) -> None:
        thread = threading.Thread(target=self._run, daemon=True)
        thread.start()
        self._ready.wait(timeout=5.0)

    def _run(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._listen())

    async def _listen(self) -> None:
        try:
            async with websockets.connect(self.uri, proxy=None) as ws:
                self._ws = ws
                self._ready.set()
                async for raw in ws:
                    msg = json.loads(raw)
                    self.incoming.put(msg)
                    if self.on_message:
                        self.on_message(msg)
        except OSError:
            # Serveur hors ligne ou inaccessible
            return

    def send(self, payload: dict[str, Any]) -> None:
        if self._loop and self._ws:
            asyncio.run_coroutine_threadsafe(self._ws.send(json.dumps(payload)), self._loop)

    def close(self) -> None:
        if self._loop and self._ws:
            asyncio.run_coroutine_threadsafe(self._ws.close(), self._loop)