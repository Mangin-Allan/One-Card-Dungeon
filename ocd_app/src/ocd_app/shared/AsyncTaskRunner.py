import threading
import multiprocessing
import queue
from collections.abc import Callable
from typing import Generic, TypeVar

T = TypeVar("T")


class AsyncTask(Generic[T]):
    """Exécute une tâche dans un thread daemon sans bloquer Pygame."""

    def __init__(self, fn: Callable[[], T]) -> None:
        self._done = threading.Event()
        self._cancelled = threading.Event()
        self.result: T | None = None
        self.error: Exception | None = None
        self._thread = threading.Thread(target=self._worker, args=(fn,), daemon=True)
        self._thread.start()

    @property
    def done(self) -> bool:
        """Whether the task finished (or was cancelled)."""
        return self._done.is_set()

    def cancel(self) -> None:
        """Prevent a finished result from being published to the caller."""
        self._cancelled.set()

    def _worker(self, fn: Callable[[], T]) -> None:
        try:
            result = fn()
            if not self._cancelled.is_set():
                self.result = result
        except Exception as exc: # noqa: BLE001
            if not self._cancelled.is_set():
                self.error = exc
        finally:
            self._done.set()


class ProcessTask(Generic[T]):
    """Run CPU-heavy work in a separate Python process."""

    def __init__(self, fn: Callable[..., T], *args: object) -> None:
        self._results: multiprocessing.Queue[tuple[str, object]] = multiprocessing.Queue(1)
        self._process = multiprocessing.Process(target=self._worker, args=(fn, args), daemon=True)
        self._process.start()
        self.result: T | None = None
        self.error: Exception | None = None
        self._finished = False

    @property
    def done(self) -> bool:
        if self._finished:
            return True
        try:
            status, value = self._results.get_nowait()
        except queue.Empty:
            return False
        self._finished = True
        if status == "ok":
            self.result = value  # type: ignore[assignment]
        else:
            self.error = RuntimeError(str(value))
        return True

    def cancel(self) -> None:
        if self._process.is_alive():
            self._process.terminate()
        self._process.join(timeout=1)
        self._finished = True

    def _worker(self, fn: Callable[..., T], args: tuple[object, ...]) -> None:
        try:
            self._results.put(("ok", fn(*args)))
        except Exception as exc:  # noqa: BLE001
            self._results.put(("error", f"{type(exc).__name__}: {exc}"))
