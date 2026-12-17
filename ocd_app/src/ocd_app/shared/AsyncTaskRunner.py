import multiprocessing
import queue
from collections.abc import Callable
from typing import Generic, TypeVar

T = TypeVar("T")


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
