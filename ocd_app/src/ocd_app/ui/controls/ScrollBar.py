"""A thin bar beside a list box: it shows which part of the list is seen, and moves it."""

from __future__ import annotations

import pygame
from ocd_app.services.Themes import Theme
from ocd_app.ui.controls.ListBox import ListBox, ScrollPosition
from ocd_app.ui.Node import Node, Prop
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class ScrollBar(Node):
    """
    The scroll bar of a list box: a track, and a thumb whose height is the part of the list shown.

    It follows the scroll of the list (the wheel, a resize...) and moves it: a click on the thumb
    grabs it, a click on the track brings the thumb under the mouse, and the thumb then follows
    the mouse until the button is released, even out of the bar. The wheel over it scrolls the list.
    While the whole list fits, nothing is drawn and the clicks go through; it keeps its place,
    so the list does not change width when it starts overflowing.

    Put it beside the list, in a ``Row`` for example: ``Row(gap=12, children=[panel, ScrollBar(theme, list_box)])``.

    Attributes:
        MIN_THUMB_HEIGHT (int): The thumb never gets smaller, however long the list.
        theme (Theme): The graphic charter.
        target (ListBox): The list it scrolls.
    """

    interactive = True
    MIN_THUMB_HEIGHT: int = 32

    def __init__(
        self,
        theme: Theme,
        target: ListBox,
        *,
        width: int = 8,
        height: int | None = None,
        visible: Prop[bool] = True,
    ) -> None:
        """
        Create the scroll bar of a list box.

        Args:
            theme (Theme): The graphic charter.
            target (ListBox): The list it shows and scrolls.
            width (int): The width of the bar.
            height (int | None): The height asked to the parent (by default, all of it).
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        super().__init__(width=width, height=height, visible=visible)
        self.theme = theme
        self.target = target
        self._position = ScrollPosition()
        self._grab: int | None = None  # while dragging: where the thumb was grabbed, from its top
        self.bind(target.position, self._set_position)

    @property
    def scrollable(self) -> bool:
        """Whether the list is longer than what it shows: only then is the bar drawn and used."""
        return self._position.total > self._position.shown

    @property
    def dragging(self) -> bool:
        """Whether the thumb follows the mouse."""
        return self._grab is not None

    def _set_position(self, position: ScrollPosition) -> None:
        self._position = position
        self.invalidate()

    def thumb_rect(self) -> Rect:
        """
        Where the thumb is drawn: its height is the part of the list shown, its top the scroll.

        Returns:
            Rect: The rectangle of the thumb, in screen pixels (the whole track when all fits).
        """
        track, position = self.rect, self._position
        if not self.scrollable:
            return Rect(track)
        height = min(track.height, max(self.MIN_THUMB_HEIGHT, track.height * position.shown // position.total))
        travel = track.height - height
        top = track.top + travel * position.first // position.last_first
        return Rect(track.left, top, track.width, height)

    def handle_event(self, event: Event) -> bool:
        """Grab and drag the thumb, click on the track, or turn the wheel over the bar."""
        if not self.scrollable and not self.dragging:
            return False  # nothing to scroll: the event goes to what is under the bar
        if event.type == pygame.MOUSEWHEEL:
            self.target.scroll_by(-event.y)
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            thumb = self.thumb_rect()
            self._grab = event.pos[1] - thumb.top if thumb.collidepoint(event.pos) else thumb.height // 2
            self._follow(event.pos[1])
            if self.root is not None:
                self.root.capture(self)
            return True
        if event.type == pygame.MOUSEMOTION and self.dragging:
            self._follow(event.pos[1])
            return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self._grab = None
            if self.root is not None:
                self.root.capture(None)
            return True
        return self.dragging  # the other mouse events of a drag stop here

    def _follow(self, y: int) -> None:
        """Scroll the list so that the grabbed point of the thumb is at a height."""
        if self._grab is None:
            return
        thumb = self.thumb_rect()
        travel = self.rect.height - thumb.height
        if travel <= 0:
            return
        top = max(0, min(travel, y - self._grab - self.rect.top))
        self.target.scroll_to(round(top * self._position.last_first / travel))

    def dispose(self) -> None:
        if self.dragging and self.root is not None:
            self.root.capture(None)
        self._grab = None
        super().dispose()

    def draw(self, surface: Surface) -> None:
        if not self.scrollable:
            return
        pygame.draw.rect(surface, self.theme.GRIS_BORD, self.rect)
        pygame.draw.rect(surface, self.theme.CUIVRE_CLAIR, self.thumb_rect())
