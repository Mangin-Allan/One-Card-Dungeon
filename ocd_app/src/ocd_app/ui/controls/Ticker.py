"""An invisible node that calls a function at each frame."""

from __future__ import annotations

from collections.abc import Callable

from ocd_app.ui.Node import Node


class Ticker(Node):
    """
    Call a function at each frame, for a view model that polls something: the answer of a
    request run in a thread, the messages of the game server...

    The view model updates its ``Observable`` values from what it finds, and the nodes bound to
    them redraw themselves: the view has nothing else to do.

    Attributes:
        tick (Callable[[int], object]): Called with the time since the last frame, in milliseconds.
    """

    def __init__(self, tick: Callable[[int], object]) -> None:
        """
        Create the ticker.

        Args:
            tick (Callable[[int], object]): Called at each frame with the time since the last one, in ms.
        """
        super().__init__(width=0, height=0)
        self.tick = tick
        self.animated = True

    def update(self, dt_ms: int) -> None:
        self.tick(dt_ms)
