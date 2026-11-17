"""Show a canvas of fixed size in a resizable window, without the views knowing it.

The views draw on ``canvas`` and keep calling ``pygame.display.update`` with canvas
regions: once installed, this service scales those regions into the window and
pushes the matching window regions. Mouse events go the other way with map_event.
"""

from collections.abc import Callable, Sequence

import pygame
from ocd_app.services.Viewport import Size, Viewport
from pygame import Rect, Surface
from pygame.event import Event

# What pygame.display.update accepts: one rect, several rects, or None (whole screen).
UpdateArgument = Rect | Sequence[Rect] | None

_MOUSE_EVENTS = (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)
_BARS_COLOR = (0, 0, 0)


class ScaledDisplay:
    """
    Scale the canvas of the views to the window, keeping its ratio (black bars around).

    Attributes:
        canvas (Surface): The surface of the logical size the views draw on.
        viewport (Viewport): Where the canvas is placed in the window.

    Methods:
        install(self) -> None:
            Wrap pygame.display.update and flip, and place the canvas in the current window.
        uninstall(self) -> None:
            Give back the original pygame functions.
        resize(self, window: Surface) -> None:
            Place the canvas in the resized window and show it all again.
        map_event(self, event: Event) -> Event:
            Convert the position of a mouse event to the canvas.
    """

    def __init__(self, logical_size: Size) -> None:
        """
        Create the display (it does nothing until install).

        Args:
            logical_size (Size): The size of the canvas the views draw on.
        """
        self.canvas = Surface(logical_size)
        self.viewport = Viewport(logical_size)
        self._window: Surface | None = None
        self._scaled = Surface(logical_size)
        self._original_update: Callable[..., None] = pygame.display.update
        self._original_flip: Callable[[], None] = pygame.display.flip

    def install(self) -> None:
        """Wrap pygame.display.update and flip, and place the canvas in the current window."""
        self._original_update = pygame.display.update
        self._original_flip = pygame.display.flip
        # setattr: the wrappers do not have the exact overloads of the pygame stubs.
        setattr(pygame.display, "update", self._update)  # noqa: B010
        setattr(pygame.display, "flip", self._flip)  # noqa: B010
        self._place(pygame.display.get_surface())

    def uninstall(self) -> None:
        """Give back the original pygame functions."""
        setattr(pygame.display, "update", self._original_update)  # noqa: B010
        setattr(pygame.display, "flip", self._original_flip)  # noqa: B010

    def resize(self, window: Surface) -> None:
        """
        Place the canvas in the resized window and show it all again.

        Args:
            window (Surface): The display surface after the resize.
        """
        self._place(window)
        window.fill(_BARS_COLOR)
        self._update(None)
        self._original_update()

    def map_event(self, event: Event) -> Event:
        """
        Convert the position of a mouse event from the window to the canvas.

        Args:
            event (Event): The event received from pygame.

        Returns:
            Event: A copy with the canvas position for a mouse event, the same event otherwise.
        """
        if event.type not in _MOUSE_EVENTS:
            return event
        attributes = dict(event.dict)
        attributes["pos"] = self.viewport.to_logical(event.pos)
        if "rel" in attributes:
            rel_x, rel_y = event.rel
            scale = self.viewport.scale
            attributes["rel"] = (round(rel_x / scale), round(rel_y / scale))
        return Event(event.type, attributes)

    def _place(self, window: Surface | None) -> None:
        """Fit the canvas in the window and prepare the scaled copy."""
        self._window = window
        if window is not None:
            self.viewport.fit(window.get_size())
            self._scaled = Surface(self.viewport.rect.size)

    def _update(self, rectangle: UpdateArgument = None) -> None:
        """Scale the canvas regions into the window and push the matching window regions."""
        window = self._window
        if window is None:
            return
        canvas_rect = self.canvas.get_rect()
        if rectangle is None:
            regions = [canvas_rect]
        elif isinstance(rectangle, Rect):
            regions = [Rect(rectangle)]
        else:
            regions = [Rect(rect) for rect in rectangle]

        pygame.transform.scale(self.canvas, self.viewport.rect.size, self._scaled)
        window_rects: list[Rect] = []
        for region in regions:
            region = region.clip(canvas_rect)
            if not region.width or not region.height:
                continue
            window_rect = self.viewport.to_window(region).clip(self.viewport.rect)
            area = window_rect.move(-self.viewport.rect.left, -self.viewport.rect.top)
            window.blit(self._scaled, window_rect, area)
            window_rects.append(window_rect)
        if window_rects:
            self._original_update(window_rects)

    def _flip(self) -> None:
        """Push the whole canvas."""
        self._update(None)
