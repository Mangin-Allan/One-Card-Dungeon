"""The work a view model waits for: requests run in the background, and values it watches."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TypeVar

from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.ui.Observable import Readable, Subscription

T = TypeVar("T")


class Tasks:
    """
    The background work of a view model, cancelled all at once when its screen goes away.

    - ``run(job, on_done)``: ``job`` runs in a thread (a request to the API...), then ``on_done``
      receives its result on the thread of the game loop, where it can change the observables
      and navigate. No polling: nothing happens until the answer comes.
    - ``watch(source, callback)``: ``callback`` receives the value of an observable now and at
      each change (a value of a shared service, which lives longer than the screen).
    - ``later(callback)``: ``callback`` runs at the next frame (not while a view is being built).
    - ``cancel()``: the results still running are ignored, and the watched values are left.
      A ``ComposedView`` cancels the ``tasks`` of its view model when it is replaced.

    ``child()`` gives a group cancelled with this one, or alone before (a popup that closes).

    Attributes:
        cancelled (bool): Whether the group is cancelled: nothing is delivered anymore.
    """

    def __init__(self) -> None:
        """Create an empty group."""
        self.cancelled = False
        self._subscriptions: list[Subscription] = []
        self._children: list[Tasks] = []

    @staticmethod
    def start_thread(job: Callable[[], None]) -> None:
        """
        Run a job in a new thread, which does not keep the application open (replaced in tests).

        Args:
            job (Callable[[], None]): The job.
        """
        threading.Thread(target=job, daemon=True).start()

    def run(
        self,
        job: Callable[[], T],
        on_done: Callable[[T], object],
        on_error: Callable[[Exception], object] | None = None,
    ) -> None:
        """
        Run a job in the background, then give its result on the thread of the game loop.

        The job must not touch the observables nor pygame: it only computes or waits (a request),
        and returns what ``on_done`` applies.

        Args:
            job (Callable[[], T]): The work to do in the background.
            on_done (Callable[[T], object]): Receives the result, on the thread of the game loop.
            on_error (Callable[[Exception], object] | None): Receives the exception raised by the job,
                on the thread of the game loop. Without it, the exception is raised there again
                (a bug must not go unnoticed).
        """
        if self.cancelled:
            return

        def worker() -> None:
            try:
                result = job()
            except Exception as error:  # noqa: BLE001 - given back to the game loop
                failure = error  # `error` is deleted at the end of the except block
                MainThreadExecutor.call_soon(lambda: self._fail(failure, on_error))
                return
            MainThreadExecutor.call_soon(lambda: self._deliver(on_done, result))

        self.start_thread(worker)

    def watch(self, source: Readable[T], callback: Callable[[T], object], *, now: bool = True) -> None:
        """
        Follow a value until the group is cancelled: the callback receives it now, then at each change.

        Args:
            source (Readable[T]): The value followed (changed on the thread of the game loop).
            callback (Callable[[T], object]): Receives the value.
            now (bool): Whether the callback also receives the current value at once (False: the
                changes only).
        """
        if self.cancelled:
            return
        self._subscriptions.append(source.subscribe(lambda value: self._notify(callback, value)))
        if now:
            callback(source.value)

    def later(self, callback: Callable[[], object]) -> None:
        """
        Run a callback at the next frame, on the thread of the game loop, unless cancelled before.

        For what must not happen while the screen is being built (navigate to another screen).

        Args:
            callback (Callable[[], object]): The call.
        """
        if not self.cancelled:
            MainThreadExecutor.call_soon(lambda: self._deliver(lambda _none: callback(), None))

    def child(self) -> Tasks:
        """
        A group cancelled with this one, or alone before.

        Returns:
            Tasks: The new group (already cancelled if this one is).
        """
        child = Tasks()
        if self.cancelled:
            child.cancel()
        else:
            self._children.append(child)
        return child

    def cancel(self) -> None:
        """Ignore the results still running and leave the watched values, with the child groups."""
        self.cancelled = True
        for subscription in self._subscriptions:
            subscription.cancel()
        self._subscriptions.clear()
        for child in self._children:
            child.cancel()
        self._children.clear()

    @staticmethod
    def _notify(callback: Callable[[T], object], value: T) -> None:
        callback(value)

    def _deliver(self, on_done: Callable[[T], object], result: T) -> None:
        if not self.cancelled:  # read on the thread of the game loop: no race with cancel
            on_done(result)

    def _fail(self, error: Exception, on_error: Callable[[Exception], object] | None) -> None:
        if self.cancelled:
            return
        if on_error is None:
            raise error
        on_error(error)
