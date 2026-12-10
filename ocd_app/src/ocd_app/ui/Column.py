"""A container that places its children from top to bottom."""

from __future__ import annotations

from collections.abc import Iterable

from ocd_app.ui.Insets import NO_INSETS, Insets
from ocd_app.ui.Node import Node, Prop
from pygame.rect import Rect


class Column(Node):
    """
    Place the children from top to bottom, inside the padding and separated by the gap.

    A child with a height keeps it; the children without one share the remaining height
    (a ``Spacer()`` pushes the next children to the bottom), each up to ``max_fill_height`` if
    given. A child with a width is centered (never wider than the column), the others take the
    whole width. The hidden children take no space.

    Attributes:
        gap (int): The space between two visible children.
        padding (Insets): The space kept inside the edges of the column.
        max_fill_height (int | None): The greatest height of a child without height (None: no limit).
            The space they leave stays at the bottom: menu buttons that grow with the screen, up
            to their normal height.
    """

    packs_children = True

    def __init__(
        self,
        *,
        children: Iterable[Node] = (),
        gap: int = 0,
        padding: Insets = NO_INSETS,
        max_fill_height: int | None = None,
        width: int | None = None,
        height: int | None = None,
        visible: Prop[bool] = True,
    ) -> None:
        self.gap = gap
        self.padding = padding
        self.max_fill_height = max_fill_height
        super().__init__(children=children, width=width, height=height, visible=visible)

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
        if self.max_fill_height is not None and share >= self.max_fill_height:
            share, remainder = self.max_fill_height, 0
        top = inner.top
        for child in shown:
            if child.height is not None:
                height = child.height
            else:
                height = share + (remainder if child is fillers[-1] else 0)
            width = inner.width if child.width is None else min(child.width, inner.width)
            child.arrange(Rect(inner.centerx - width // 2, top, width, height))
            top += height + self.gap
