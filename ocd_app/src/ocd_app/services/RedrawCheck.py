"""Check that a view pushes to the display every pixel it changes, and only that.

Used by the view tests (and by the view template)::

    def test_my_view_redraws_only_what_changes(screen: Surface) -> None:
        view = make_view(screen, MyView)
        with UpdateSpy(screen) as spy:
            updates = play(view, spy, [motion(button_center), click(button_center)])
        assert not any(is_full_screen(rects, screen) for rects in updates)

``play`` raises an AssertionError as soon as an event changes a pixel of the
screen without giving it to ``pygame.display.update``: a dirty region was
forgotten or is too small. It does not depend on pytest.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from types import TracebackType
from typing import cast, final

import pygame
from ocd_app.managers.NavigationManager import NavigationManager, ViewFactory
from ocd_app.services.Themes import Theme
from ocd_app.views.ComposedView import ComposedView
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

# What the views give to pygame.display.update: one Rect, several, or nothing (whole screen).
UpdateArgument = Rect | Sequence[Rect] | None


@final
class UpdateSpy:
    """
    Record the regions given to pygame.display.update / flip instead of pushing them.

    It is a context manager: the pygame functions are replaced inside the ``with``
    block only.

    Attributes:
        screen (Surface): The display surface, used when the whole screen is updated.
        rects (list[Rect]): The regions updated since the last reset.
    """

    def __init__(self, screen: Surface) -> None:
        """
        Create the spy (it records nothing until the ``with`` block starts).

        Args:
            screen (Surface): The display surface.
        """
        self.screen: Surface = screen
        self.rects: list[Rect] = []
        self._original_update: Callable[..., None] = pygame.display.update
        self._original_flip: Callable[[], None] = pygame.display.flip

    def __enter__(self) -> UpdateSpy:
        """Replace pygame.display.update and flip by the recorders."""
        self._original_update = pygame.display.update
        self._original_flip = pygame.display.flip
        # setattr: the replacement does not have the exact overloads of the pygame stubs.
        pygame.display.update = self._update
        pygame.display.flip = self._flip
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Give back the pygame functions, even if the block failed."""
        pygame.display.update = self._original_update
        pygame.display.flip = self._original_flip

    def _update(self, rectangle: UpdateArgument = None) -> None:
        """
        Record the regions instead of pushing them.

        Args:
            rectangle (UpdateArgument): What pygame.display.update was given (None for the whole screen).
        """
        if rectangle is None:
            self.rects.append(self.screen.get_rect())
        elif isinstance(rectangle, Rect):
            self.rects.append(Rect(rectangle))
        else:
            self.rects.extend(Rect(rect) for rect in rectangle)

    def _flip(self) -> None:
        self.rects.append(self.screen.get_rect())


def motion(position: tuple[int, int]) -> Event:
    """Build a mouse move event to the position."""
    return Event(pygame.MOUSEMOTION, pos=position, rel=(1, 0), buttons=(0, 0, 0))


def click(position: tuple[int, int]) -> Event:
    """Build a left click event at the position."""
    return Event(pygame.MOUSEBUTTONDOWN, pos=position, button=1)


def key(key_code: int) -> Event:
    """Build a key press event."""
    return Event(pygame.KEYDOWN, key=key_code, mod=0, unicode="", scancode=0)


def make_view(screen: Surface, factory: ViewFactory) -> ComposedView:
    """
    Create a view through a NavigationManager, as the app does, and return it.

    Args:
        screen (Surface): The display surface.
        factory (ViewFactory): The view class (or factory).

    Returns:
        ComposedView: The created view, already drawn.
    """
    return NavigationManager(factory, screen, Theme()).current_view


def changed_pixels_outside(before: Surface, after: Surface, rects: Sequence[Rect]) -> int:
    """
    Count the pixels that changed between two screens without being in any of the rects.

    Args:
        before (Surface): The screen before the event.
        after (Surface): The screen after the event.
        rects (Sequence[Rect]): The regions pushed to the display.

    Returns:
        int: The number of changed pixels that were not pushed.
    """
    width, height = after.get_size()
    image_tobytes = cast(
        Callable[[Surface, str], bytes], getattr(pygame.image, "tobytes")  # noqa: B009
    )
    before_bytes = image_tobytes(before, "RGB")
    after_bytes = image_tobytes(after, "RGB")
    row_size = width * 3
    outside = 0
    for y in range(height):
        start = y * row_size
        if before_bytes[start:start + row_size] == after_bytes[start:start + row_size]:
            continue
        for x in range(width):
            pixel = start + x * 3
            if before_bytes[pixel:pixel + 3] != after_bytes[pixel:pixel + 3] and not any(
                rect.collidepoint(x, y) for rect in rects
            ):
                outside += 1
    return outside


def play(view: ComposedView, spy: UpdateSpy, events: Sequence[Event]) -> list[list[Rect]]:
    """
    Send the events to the view one by one and check that each one pushed every pixel it changed.

    Args:
        view (ComposedView): The view under test.
        spy (UpdateSpy): The active spy (inside its ``with`` block).
        events (Sequence[Event]): The events to send.

    Returns:
        list[list[Rect]]: For each event, the regions it gave to pygame.display.update.

    Raises:
        AssertionError: If an event changed pixels without pushing them.
    """
    updates: list[list[Rect]] = []
    for event in events:
        before = view.screen.copy()
        spy.rects = []
        view.handle_event(event)
        outside = changed_pixels_outside(before, view.screen, spy.rects)
        if outside:
            position: object = getattr(event, "pos", "")
            raise AssertionError(
                f"{pygame.event.event_name(event.type)} {position} changed "
                f"{outside} pixel(s) without pushing them to the display"
            )
        updates.append(spy.rects)
    return updates


def is_full_screen(rects: Sequence[Rect], screen: Surface) -> bool:
    """
    Tell whether the regions cover the whole screen (a full redraw).

    Args:
        rects (Sequence[Rect]): The regions pushed for one event.
        screen (Surface): The display surface.

    Returns:
        bool: True if one of the regions is the whole screen.
    """
    return any(rect.size == screen.get_size() for rect in rects)
