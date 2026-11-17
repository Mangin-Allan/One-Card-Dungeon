"""Stretch the canvas of the views to the whole window, whatever its size."""

import math
from collections.abc import Callable, Sequence

import pygame
from pygame import Rect, Surface
from pygame.event import Event

# What pygame.display.update accepts: one rect, several rects, or None (whole screen).
UpdateArgument = Rect | Sequence[Rect] | None

_MOUSE_EVENTS = (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)


class StretchedDisplay:
    """
    The views draw on a canvas of fixed size and keep calling pygame.display.update with
    canvas regions: once installed, the canvas is stretched to the window and the matching
    window regions are pushed. Mouse positions go the other way with map_event.

    Attributes:
        canvas (Surface): The surface of fixed size the views draw on.

    Methods:
        install(self) -> None:
            Wrap pygame.display.update and flip.
        uninstall(self) -> None:
            Give back the pygame functions.
        resize(self) -> None:
            Show the whole canvas in the resized window.
        map_event(self, event: Event) -> Event:
            Convert the position of a mouse event to the canvas.
    """

    def __init__(self, size: tuple[int, int]) -> None:
        """
        Create the canvas (nothing is shown until install).

        Args:
            size (tuple[int, int]): The size of the canvas.
        """
        self.canvas = Surface(size)
        self._original_update: Callable[..., None] = pygame.display.update
        self._original_flip: Callable[[], None] = pygame.display.flip

    def install(self) -> None:
        """Wrap pygame.display.update and flip."""
        self._original_update = pygame.display.update
        self._original_flip = pygame.display.flip
        # setattr: the wrappers do not have the exact overloads of the pygame stubs.
        setattr(pygame.display, "update", self._update)  # noqa: B010
        setattr(pygame.display, "flip", self._update)  # noqa: B010

    def uninstall(self) -> None:
        """Give back the pygame functions."""
        setattr(pygame.display, "update", self._original_update)  # noqa: B010
        setattr(pygame.display, "flip", self._original_flip)  # noqa: B010

    def resize(self) -> None:
        """Show the whole canvas in the resized window (nothing else would redraw it)."""
        self._update(None)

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
        scale_x, scale_y = self._scale()
        attributes = dict(event.dict)
        attributes["pos"] = (int(event.pos[0] / scale_x), int(event.pos[1] / scale_y))
        if "rel" in attributes:
            attributes["rel"] = (round(event.rel[0] / scale_x), round(event.rel[1] / scale_y))
        return Event(event.type, attributes)

    def _scale(self) -> tuple[float, float]:
        """The number of window pixels for one canvas pixel, on each axis."""
        window_width, window_height = pygame.display.get_surface().get_size()
        width, height = self.canvas.get_size()
        return window_width / width, window_height / height

    def _update(self, rectangle: UpdateArgument = None) -> None:
        """Stretch the canvas to the window and push the window regions of the canvas regions."""
        window = pygame.display.get_surface()
        if rectangle is None:
            regions = [self.canvas.get_rect()]
        elif isinstance(rectangle, Rect):
            regions = [rectangle]
        else:
            regions = list(rectangle)
        pygame.transform.scale(self.canvas, window.get_size(), window)
        scale_x, scale_y = self._scale()
        pushed = [
            Rect(
                math.floor(region.left * scale_x),
                math.floor(region.top * scale_y),
                math.ceil(region.right * scale_x) - math.floor(region.left * scale_x),
                math.ceil(region.bottom * scale_y) - math.floor(region.top * scale_y),
            )
            for region in map(Rect, regions)
        ]
        self._original_update(pushed)
