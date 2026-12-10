"""Bring work done in other threads back to the thread of the game loop."""

from __future__ import annotations

import queue
from collections.abc import Callable
from typing import ClassVar


class MainThreadExecutor:
    """
    The calls that other threads leave for the game loop, run once per frame by the loop.

    pygame, the nodes and the observables must only be touched by the thread of the game loop.
    A thread that has something to apply (the answer of a request, a message of the lobby)
    leaves it here with ``call_soon``; the game loop runs it with ``run_pending``, between the
    events and the update of the view, which then pushes what changed.

    Most code does not use it directly: ``Tasks`` runs a job in the background and gives its
    result back through it.

    Methods:
        call_soon(cls, call: Callable[[], object]) -> None:
            From any thread: run a call on the thread of the game loop, at its next frame.
        run_pending(cls) -> int:
            From the game loop only: run the calls left so far.
        clear(cls) -> None:
            Forget the calls left (between two tests).
    """

    _calls: ClassVar[queue.SimpleQueue[Callable[[], object]]] = queue.SimpleQueue()

    @classmethod
    def call_soon(cls, call: Callable[[], object]) -> None:
        """
        From any thread: run a call on the thread of the game loop, at its next frame.

        Args:
            call (Callable[[], object]): The call (its result is ignored).
        """
        cls._calls.put(call)

    @classmethod
    def run_pending(cls) -> int:
        """
        From the game loop only: run the calls left so far, in the order they came.

        A call left meanwhile (by a call that is run) waits for the next frame: the loop never
        spins here.

        Returns:
            int: How many calls were run.
        """
        count = cls._calls.qsize()
        for _ in range(count):
            cls._calls.get_nowait()()
        return count

    @classmethod
    def clear(cls) -> None:
        """Forget the calls left (between two tests)."""
        while not cls._calls.empty():
            cls._calls.get_nowait()
