"""The space kept inside the edges of a container."""

from __future__ import annotations

from typing import NamedTuple

from pygame.rect import Rect


class Insets(NamedTuple):
    """
    The space kept inside each edge of a container, in pixels.

    Methods:
        all(size: int) -> Insets:
            The same space on the four edges.
        symmetric(horizontal: int = 0, vertical: int = 0) -> Insets:
            One space for the left and right edges, one for the top and bottom.
        shrink(self, rect: Rect) -> Rect:
            The rectangle inside the edges.
    """

    left: int = 0
    top: int = 0
    right: int = 0
    bottom: int = 0

    @staticmethod
    def all(size: int) -> Insets:
        """The same space on the four edges."""
        return Insets(size, size, size, size)

    @staticmethod
    def symmetric(horizontal: int = 0, vertical: int = 0) -> Insets:
        """One space for the left and right edges, one for the top and bottom."""
        return Insets(horizontal, vertical, horizontal, vertical)

    def shrink(self, rect: Rect) -> Rect:
        """The rectangle inside the edges (never negative)."""
        return Rect(
            rect.left + self.left,
            rect.top + self.top,
            max(0, rect.width - self.left - self.right),
            max(0, rect.height - self.top - self.bottom),
        )


NO_INSETS = Insets()  # the default of the containers (a tuple: shared safely)
