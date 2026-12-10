"""A list of lines, scrolled with the wheel, in which the player selects one."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pygame
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node, Prop
from ocd_app.ui.Observable import Observable, Readable
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


@dataclass(frozen=True)
class ListItem:
    """
    A line of a list box.

    Attributes:
        text (str): The text of the line.
        selected (bool): Whether the line is highlighted as the current choice.
    """

    text: str
    selected: bool = False


@dataclass(frozen=True)
class ScrollPosition:
    """
    Which lines of a list box are shown, for a scroll bar.

    Attributes:
        first (int): The index of the first line shown.
        shown (int): How many lines fit in the box.
        total (int): How many lines the list has.
    """

    first: int = 0
    shown: int = 1
    total: int = 0

    @property
    def last_first(self) -> int:
        """The greatest index of the first line: the end of the list is then shown."""
        return max(0, self.total - self.shown)


class ListBox(Node):
    """
    The lines of the view model, one under the other, as many as fit; the wheel scrolls them.

    The scroll is a state of the screen only (how many lines fit depends on its size): the view
    model gives all the lines and is told which one is clicked, by its index in the whole list.
    Draw it in a ``Panel`` for a frame, and put a ``ScrollBar`` beside it to show and move the scroll.

    Attributes:
        on_select (Callable[[int], object] | None): Called with the index of the clicked line.
        row_height (int): The height of a line.
        scroll (int): The index of the first line shown.
    """

    interactive = True

    def __init__(
        self,
        theme: Theme,
        items: Prop[tuple[ListItem, ...]],
        *,
        on_select: Callable[[int], object] | None = None,
        row_height: int = 42,
        padding: int = 4,
        width: int | None = None,
        height: int | None = None,
        visible: Prop[bool] = True,
    ) -> None:
        """
        Create a list box.

        Args:
            theme (Theme): The graphic charter.
            items (Prop[tuple[ListItem, ...]]): The lines, fixed or followed from the view model.
            on_select (Callable[[int], object] | None): Called with the index of the clicked line.
            row_height (int): The height of a line.
            padding (int): The space between the edges and the lines.
            width (int | None): The width asked to the parent.
            height (int | None): The height asked to the parent.
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        super().__init__(width=width, height=height, visible=visible)
        self.theme = theme
        self.on_select = on_select
        self.row_height = row_height
        self.scroll = 0
        self._padding = padding
        self._font = theme.get_font(theme.GRID * 2)
        self._items: tuple[ListItem, ...] = ()
        self._surfaces: list[Surface] = []
        self._position: Observable[ScrollPosition] = Observable(ScrollPosition())
        self.bind_prop(items, self.set_items)

    @property
    def items(self) -> tuple[ListItem, ...]:
        """The lines of the list."""
        return self._items

    @property
    def position(self) -> Readable[ScrollPosition]:
        """Which lines are shown, followed by a scroll bar."""
        return self._position

    @property
    def visible_rows(self) -> int:
        """How many lines fit in the rectangle (at least one)."""
        return max(1, (self.rect.height - 2 * self._padding) // self.row_height)

    def set_items(self, items: tuple[ListItem, ...]) -> None:
        """Show other lines; the scroll stays within the new list."""
        if items == self._items:
            return
        self._items = items
        self._surfaces = [self._font.render(item.text, False, self.theme.OS_CLAIR) for item in items]
        self._clamp_scroll()
        self.invalidate()

    def scroll_by(self, rows: int) -> None:
        """Scroll by some lines (negative: up), within the list."""
        self.scroll_to(self.scroll + rows)

    def scroll_to(self, first: int) -> None:
        """Show the lines from an index, within the list."""
        previous = self.scroll
        self.scroll = first
        self._clamp_scroll()
        if self.scroll != previous:
            self.invalidate()

    def on_arranged(self) -> None:
        self._clamp_scroll()  # more or fewer lines fit

    def _clamp_scroll(self) -> None:
        self.scroll = max(0, min(self.scroll, len(self._items) - self.visible_rows))
        self._position.value = ScrollPosition(self.scroll, self.visible_rows, len(self._items))

    def row_rect(self, index: int) -> Rect:
        """
        Where a line is drawn, by its index in the whole list (it may be out of the box).

        Args:
            index (int): The index of the line.

        Returns:
            Rect: Its rectangle, in screen pixels.
        """
        return Rect(
            self.rect.left + self._padding,
            self.rect.top + self._padding + (index - self.scroll) * self.row_height,
            self.rect.width - 2 * self._padding,
            self.row_height,
        )

    def handle_event(self, event: Event) -> bool:
        """The wheel scrolls; a click on a line selects it."""
        if event.type == pygame.MOUSEWHEEL:
            self.scroll_by(-event.y)
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            index = (event.pos[1] - self.rect.top - self._padding) // self.row_height + self.scroll
            if 0 <= index < len(self._items) and self.on_select is not None:
                self.on_select(index)
            return True
        return False

    def draw(self, surface: Surface) -> None:
        previous_clip = surface.get_clip()
        surface.set_clip(self.rect.inflate(-self._padding, -self._padding).clip(previous_clip))
        last = min(len(self._items), self.scroll + self.visible_rows)
        for index in range(self.scroll, last):
            row = self.row_rect(index)
            if self._items[index].selected:
                pygame.draw.rect(surface, self.theme.FER_NOIR, row)
            text = self._surfaces[index]
            surface.blit(text, text.get_rect(midleft=(row.left + 12, row.centery)))
        surface.set_clip(previous_clip)
