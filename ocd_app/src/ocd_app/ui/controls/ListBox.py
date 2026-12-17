"""A list of rows (any nodes), as many as fit, moved by the wheel or a scroll bar."""

from __future__ import annotations

from dataclasses import dataclass

import pygame
from ocd_app.ui.Node import Node, Prop
from ocd_app.ui.Observable import Observable, Readable
from pygame.event import Event
from pygame.rect import Rect


@dataclass(frozen=True)
class ScrollPosition:
    """
    Which rows of a list box are shown, for a scroll bar.

    Attributes:
        first (int): The index of the first row shown.
        shown (int): How many rows fit in the box.
        total (int): How many rows the list has.
    """

    first: int = 0
    shown: int = 1
    total: int = 0

    @property
    def last_first(self) -> int:
        """The greatest index of the first row: the end of the list is then shown."""
        return max(0, self.total - self.shown)


class ListBox(Node):
    """
    The rows given by the view model (any nodes), one under the other, as many as fit; the wheel scrolls them.

    The rows are built by the view from the view model (a ``TextRow`` for a line of text, a node
    of its own for more) and handle their own clicks. The list only places the ones in view and
    hides the others. The scroll is a state of the screen only (how many rows fit depends on its
    size): the view model gives all the rows. Draw it in a ``Panel`` for a frame, and put a
    ``ScrollBar`` beside it to show and move the scroll.

    Two ways to size the rows: a fixed height (``row_height``, as many rows as fit) or a fixed
    number (``rows``, each at most ``row_height`` high, smaller on a short screen).

    Attributes:
        row_height (int): The height of a row (the greatest one when ``rows`` is given).
        rows (int | None): How many rows are shown at once (None: as many as fit).
        gap (int): The space between two rows.
        scroll (int): The index of the first row shown.
    """

    interactive = True  # the wheel over the list, or over a row that lets it through

    def __init__(
        self,
        items: Prop[tuple[Node, ...]],
        *,
        row_height: int = 42,
        rows: int | None = None,
        gap: int = 0,
        padding: int = 4,
        width: int | None = None,
        height: int | None = None,
        visible: Prop[bool] = True,
    ) -> None:
        """
        Create a list box.

        Args:
            items (Prop[tuple[Node, ...]]): The rows, fixed or followed from the view model (built again when it changes).
            row_height (int): The height of a row (the greatest one when ``rows`` is given).
            rows (int | None): How many rows are shown at once (None: as many as fit).
            gap (int): The space between two rows.
            padding (int): The space between the edges and the rows.
            width (int | None): The width asked to the parent.
            height (int | None): The height asked to the parent.
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        super().__init__(width=width, height=height, visible=visible)
        self.row_height = row_height
        self.rows = rows
        self.gap = gap
        self.scroll = 0
        self._padding = padding
        self._items: tuple[Node, ...] = ()
        self._position: Observable[ScrollPosition] = Observable(ScrollPosition())
        self.bind_prop(items, self.set_items)

    @property
    def items(self) -> tuple[Node, ...]:
        """The rows of the list."""
        return self._items

    @property
    def position(self) -> Readable[ScrollPosition]:
        """Which rows are shown, followed by a scroll bar."""
        return self._position

    @property
    def visible_rows(self) -> int:
        """How many rows are shown at once (at least one)."""
        if self.rows is not None:
            return max(1, self.rows)
        return max(1, (self._room + self.gap) // (self.row_height + self.gap))

    @property
    def shown_row_height(self) -> int:
        """The height of a row now."""
        if self.rows is None:
            return self.row_height
        count = self.visible_rows
        return max(0, min(self.row_height, (self._room - (count - 1) * self.gap) // count))

    @property
    def _room(self) -> int:
        return self.rect.height - 2 * self._padding

    def set_items(self, items: tuple[Node, ...]) -> None:
        """Show other rows (the old ones are disposed); the scroll stays within the new list."""
        if items is self._items:
            return
        root = self.root
        for old in self.children:
            old.invalidate_tree()
            old.dispose()
            old.parent = None
            if root is not None:
                root.detach(old)
        self.children = []
        self._items = items
        for row in items:
            row.visible = False  # until placed in view
            self.add(row)
        self._clamp_scroll()
        if root is not None:
            self.invalidate_layout()

    def scroll_by(self, rows: int) -> None:
        """Scroll by some rows (negative: up), within the list."""
        self.scroll_to(self.scroll + rows)

    def scroll_to(self, first: int) -> None:
        """Show the rows from an index, within the list."""
        previous = self.scroll
        self.scroll = first
        self._clamp_scroll()
        if self.scroll != previous:
            self.layout_children()
            self.invalidate()
            if self.root is not None:
                self.root.request_hover_refresh()

    def on_arranged(self) -> None:
        self._clamp_scroll()  # more or fewer rows fit

    def _clamp_scroll(self) -> None:
        self.scroll = max(0, min(self.scroll, len(self._items) - self.visible_rows))
        self._position.value = ScrollPosition(self.scroll, self.visible_rows, len(self._items))

    def layout_children(self) -> None:
        """Place the rows in view, one under the other, and hide the others."""
        height, last = self.shown_row_height, self.scroll + self.visible_rows
        for index, row in enumerate(self._items):
            if self.scroll <= index < last:
                top = self.rect.top + self._padding + (index - self.scroll) * (height + self.gap)
                row.arrange(Rect(self.rect.left + self._padding, top, self.rect.width - 2 * self._padding, height))
                row.visible = True
            else:
                row.visible = False

    def handle_event(self, event: Event) -> bool:
        """The wheel scrolls the list."""
        if event.type == pygame.MOUSEWHEEL:
            self.scroll_by(-event.y)
            return True
        return False
