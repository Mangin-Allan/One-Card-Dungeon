"""A container that places its children from top to bottom."""

from __future__ import annotations

from collections.abc import Iterable

from pygame.rect import Rect

from ocd_app.ui.Insets import NO_INSETS, Insets
from ocd_app.ui.Node import Node


class Column(Node):
    """
    Place the children from top to bottom, inside the padding and separated by the gap.

    A child with a height keeps it; the children without one share the remaining height
    (a ``Spacer()`` pushes the next children to the bottom). A child with a width is centered,
    the others take the whole width. The hidden children take no space.

    Attributes:
        gap (int): The space between two visible children.
        padding (Insets): The space kept inside the edges of the column.
    """

    def __init__(
        self,
        *,
        children: Iterable[Node] = (),
        gap: int = 0,
        padding: Insets = NO_INSETS,
        width: int | None = None,
        height: int | None = None,
    ) -> None:
        self.gap = gap
        self.padding = padding
        super().__init__(children=children, width=width, height=height)

    def layout_children(self) -> None:
        """Place the visible children from top to bottom."""
        inner = self.padding.shrink(self.rect)
        shown = [child for child in self.children if child.visible]
        if not shown:
            return
        fixed = sum(child.height for child in shown if child.height is not None)
        fillers = [child for child in shown if child.height is None]
        free = max(0, inner.height - fixed - self.gap * (len(shown) - 1))
        share, remainder = divmod(free, len(fillers)) if fillers else (0, 0)
        top = inner.top
        for child in shown:
            if child.height is not None:
                height = child.height
            else:
                height = share + (remainder if child is fillers[-1] else 0)
            width = inner.width if child.width is None else child.width
            child.arrange(Rect(inner.centerx - width // 2, top, width, height))
            top += height + self.gap
