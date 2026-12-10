"""A container that places one child of a fixed size at an edge, a corner or the center."""

from __future__ import annotations

from typing import Literal

from ocd_app.ui.Insets import NO_INSETS, Insets
from ocd_app.ui.Node import Node
from pygame.rect import Rect

Anchor = Literal[
    "top-left", "top", "top-right",
    "left", "center", "right",
    "bottom-left", "bottom", "bottom-right",
]

# The position of each anchor: (horizontal, vertical), 0 = start, 1 = center, 2 = end.
_POSITIONS: dict[str, tuple[int, int]] = {
    "top-left": (0, 0), "top": (1, 0), "top-right": (2, 0),
    "left": (0, 1), "center": (1, 1), "right": (2, 1),
    "bottom-left": (0, 2), "bottom": (1, 2), "bottom-right": (2, 2),
}


class Align(Node):
    """
    Place one child at an anchor of its rectangle, inside the margin.

    The child keeps its width and height (the whole width or height when it has none, and never
    more than the space inside the margin), so it stays at the same place relative to the anchor
    when the screen changes shape: ``Align(Column(width=560), anchor="top", margin=...)`` gives a
    column of 560 pixels, or narrower on a small screen.

    Attributes:
        anchor (Anchor): Where the child is placed.
        margin (Insets): The space kept between the child and the edges.
    """

    def __init__(self, child: Node, *, anchor: Anchor = "center", margin: Insets = NO_INSETS) -> None:
        self.anchor: Anchor = anchor
        self.margin = margin
        super().__init__(children=[child])

    def layout_children(self) -> None:
        """Place the child at the anchor."""
        area = self.margin.shrink(self.rect)
        horizontal, vertical = _POSITIONS[self.anchor]
        for child in self.children:
            width = area.width if child.width is None else min(child.width, area.width)
            height = area.height if child.height is None else min(child.height, area.height)
            # 0: against the left (top) edge, 1: centered, 2: against the right (bottom) edge.
            x = area.left + (area.width - width) * horizontal // 2
            y = area.top + (area.height - height) * vertical // 2
            child.arrange(Rect(x, y, width, height))
