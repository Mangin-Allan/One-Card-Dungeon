"""A container that places its children from left to right."""

from __future__ import annotations

from collections.abc import Iterable

from ocd_app.ui.Insets import NO_INSETS, Insets
from ocd_app.ui.Node import Node, Prop
from pygame.rect import Rect


class Row(Node):
    """
    Place the children from left to right, inside the padding and separated by the gap.

    The horizontal twin of ``Column``: a child with a width keeps it; the children without one
    share the remaining width (a ``Spacer()`` pushes the next children to the right). A child with
    a height is centered vertically (never taller than the row), the others take the whole height.
    The hidden children take no space.

    Attributes:
        gap (int): The space between two visible children.
        padding (Insets): The space kept inside the edges of the row.
    """

    packs_children = True

    def __init__(
        self,
        *,
        children: Iterable[Node] = (),
        gap: int = 0,
        padding: Insets = NO_INSETS,
        width: int | None = None,
        height: int | None = None,
        visible: Prop[bool] = True,
    ) -> None:
        self.gap = gap
        self.padding = padding
        super().__init__(children=children, width=width, height=height, visible=visible)

    def layout_children(self) -> None:
        """Place the visible children from left to right."""
        inner = self.padding.shrink(self.rect)
        shown = [child for child in self.children if child.visible]
        if not shown:
            return
        fixed = sum(child.width for child in shown if child.width is not None)
        fillers = [child for child in shown if child.width is None]
        free = max(0, inner.width - fixed - self.gap * (len(shown) - 1))
        share, remainder = divmod(free, len(fillers)) if fillers else (0, 0)
        left = inner.left
        for child in shown:
            if child.width is not None:
                width = child.width
            else:
                width = share + (remainder if child is fillers[-1] else 0)
            height = inner.height if child.height is None else min(child.height, inner.height)
            child.arrange(Rect(left, inner.centery - height // 2, width, height))
            left += width + self.gap
