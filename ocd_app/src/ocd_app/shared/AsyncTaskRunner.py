import threading
from collections.abc import Callable
from typing import Generic, TypeVar

T = TypeVar("T")


class AsyncTask(Generic[T]):
    """Exécute un appel réseau dans un thread daemon sans bloquer Pygame."""

    def __init__(self, fn: Callable[[], T]) -> None:
        self.done = False
        self.result: T | None = None
        self.error: Exception | None = None
        self._thread = threading.Thread(target=self._worker, args=(fn,), daemon=True)
        self._thread.start()

    def _worker(self, fn: Callable[[], T]) -> None:
        try:
            self.result = fn()
        except Exception as exc: # noqa: BLE001
            self.error = exc
        finally:
            self.done = True