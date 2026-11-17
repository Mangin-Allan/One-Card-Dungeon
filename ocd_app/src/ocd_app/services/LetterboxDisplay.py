"""Show the canvas of the views as big as possible in the window, keeping its ratio (black bars around).

The window itself stays free: asking the window manager to keep its ratio (X11 hint) is not
reliable, GNOME gives absurd sizes when the window touches the edges of the screen.
"""

import math
from collections.abc import Callable, Sequence

import pygame
from pygame import Rect, Surface
from pygame.event import Event

# What pygame.display.update accepts: one rect, several rects, or None (whole screen).
UpdateArgument = Rect | Sequence[Rect] | None

_MOUSE_EVENTS = (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)
_BARS = (0, 0, 0)


class LetterboxDisplay:
    """
    The views draw on a canvas of fixed size and keep calling pygame.display.update with
    canvas regions: once installed, the canvas is scaled into the window, centered and with
    its ratio kept, and the matching window regions are pushed. The rest of the window is
    black. Mouse positions go the other way with map_event.

    Attributes:
        canvas (Surface): The surface of fixed size the views draw on.

    Methods:
        install(self) -> None:
            Wrap pygame.display.update and flip.
        uninstall(self) -> None:
            Give back the pygame functions.
        resize(self) -> None:
            Show the whole canvas and the bars in the resized window.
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
        self._painted_size: tuple[int, int] | None = None  # the window size whose bars are painted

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
        """
        Show the whole canvas and the bars in the resized window (nothing else would redraw it).
        A window smaller than the canvas is brought back to the size of the canvas.
        """
        width, height = pygame.display.get_surface().get_size()
        min_width, min_height = self.canvas.get_size()
        if width < min_width or height < min_height:
            # set_mode reopens the window at the size; pygame's Window.size crashes pygame 2.6 here.
            pygame.display.set_mode((max(width, min_width), max(height, min_height)), pygame.RESIZABLE)
        self._painted_size = None
        self._update(None)

    def map_event(self, event: Event) -> Event:
        """
        Convert the position of a mouse event from the window to the canvas.
        A position in the bars is outside the canvas.

        Args:
            event (Event): The event received from pygame.

        Returns:
            Event: A copy with the canvas position for a mouse event, the same event otherwise.
        """
        if event.type not in _MOUSE_EVENTS:
            return event
        viewport, scale = self._viewport()
        attributes = dict(event.dict)
        attributes["pos"] = (
            math.floor((event.pos[0] - viewport.left) / scale),
            math.floor((event.pos[1] - viewport.top) / scale),
        )
        if "rel" in attributes:
            attributes["rel"] = (round(event.rel[0] / scale), round(event.rel[1] / scale))
        return Event(event.type, attributes)

    def _viewport(self) -> tuple[Rect, float]:
        """The region of the window covered by the canvas, and the window pixels for one canvas pixel."""
        window_width, window_height = pygame.display.get_surface().get_size()
        width, height = self.canvas.get_size()
        scale = min(window_width / width, window_height / height)
        viewport = Rect(0, 0, round(width * scale), round(height * scale))
        viewport.center = (window_width // 2, window_height // 2)
        return viewport, scale

    def _update(self, rectangle: UpdateArgument = None) -> None:
        """Scale the canvas into the window and push the window regions of the canvas regions."""
        window = pygame.display.get_surface()
        repaint = window.get_size() != self._painted_size
        if repaint:
            # A new window surface (after a resize) holds anything: paint the bars, push it all.
            self._painted_size = window.get_size()
            window.fill(_BARS)
            rectangle = None
        if rectangle is None:
            regions = [self.canvas.get_rect()]
        elif isinstance(rectangle, Rect):
            regions = [rectangle]
        else:
            regions = list(rectangle)
        viewport, scale = self._viewport()
        pygame.transform.scale(self.canvas, viewport.size, window.subsurface(viewport))
        pushed = [
            Rect(
                viewport.left + math.floor(region.left * scale),
                viewport.top + math.floor(region.top * scale),
                math.ceil(region.right * scale) - math.floor(region.left * scale),
                math.ceil(region.bottom * scale) - math.floor(region.top * scale),
            ).clip(viewport)
            for region in map(Rect, regions)
        ]
        self._original_update([window.get_rect()] if repaint else pushed)
