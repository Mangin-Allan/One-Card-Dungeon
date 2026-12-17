"""Give the views a canvas of the shape of the window, scaled to fill it without bars nor distortion.

The canvas is the base size (the window at launch) widened or heightened to the ratio of the window,
then scaled to the window: the background and the frames of the views reach the edges of the window,
and the elements keep their size and their ratio. The views lay out from the size of their screen,
so when the canvas changes shape, the current view is created again on it (see NavigationManager).
"""

import math
import warnings
from collections.abc import Callable, Sequence

import pygame
from pygame.display import get_surface
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

# What pygame.display.update accepts: one rect, several rects, or None (whole screen).
UpdateArgument = Rect | Sequence[Rect] | None
Size = tuple[int, int]

_MOUSE_EVENTS = (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL)


def _display_surface() -> Surface | None:
    return get_surface()


class ResponsiveDisplay:
    """
    The views draw on canvas and keep calling pygame.display.update with canvas regions:
    once installed, the canvas is scaled to the window and the matching window regions are pushed.
    Mouse positions go the other way with map_event.

    Attributes:
        base_size (Size): The smallest canvas, and the smallest window.
        canvas (Surface): The surface the views draw on, of the shape of the window.

    Methods:
        canvas_size_for(window_size: Size, base_size: Size) -> Size:
            The canvas of the shape of a window.
        install(self) -> None:
            Wrap pygame.display.update and flip, and forbid a window smaller than the base size.
        uninstall(self) -> None:
            Give back the pygame functions.
        resize(self) -> bool:
            Follow the new size of the window.
        map_event(self, event: Event) -> Event:
            Convert the position of a mouse event to the canvas.
    """

    def __init__(self, base_size: Size) -> None:
        """
        Create the canvas at the base size (nothing is shown until install).

        Args:
            base_size (Size): The smallest canvas, and the smallest window.
        """
        self.base_size = base_size
        self.canvas = Surface(base_size)
        self._original_update: Callable[..., None] = pygame.display.update
        self._original_flip: Callable[[], None] = pygame.display.flip
        self._pushed_size: Size | None = None  # the window size last pushed in full

    @staticmethod
    def canvas_size_for(window_size: Size, base_size: Size) -> Size:
        """
        The canvas of the shape of a window: the base size, widened or heightened to its ratio.

        Args:
            window_size (Size): The size of the window.
            base_size (Size): The base size of the canvas.

        Returns:
            Size: The size of the canvas, never smaller than the base size.
        """
        window_width, window_height = window_size
        base_width, base_height = base_size
        if window_width * base_height >= window_height * base_width:  # wider than the base
            return round(base_height * window_width / window_height), base_height
        return base_width, round(base_width * window_height / window_width)

    def install(self) -> None:
        """Wrap pygame.display.update and flip, and forbid a window smaller than the base size."""
        self._original_update = pygame.display.update
        self._original_flip = pygame.display.flip
        pygame.display.update = self._update
        pygame.display.flip = self._update
        # from_display_module is deprecated by pygame-ce, but it is the only way to reach the
        # window opened by display.set_mode (the version of pygame-ce is pinned).
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            window = pygame.Window.from_display_module()  # pyright: ignore[reportDeprecated]
            window.minimum_size = self.base_size

    def uninstall(self) -> None:
        """Give back the pygame functions."""
        pygame.display.update = self._original_update
        pygame.display.flip = self._original_flip

    def resize(self) -> bool:
        """
        Follow the new size of the window: a new canvas if its shape changed, a full repaint otherwise.
        The old picture is kept in the middle of the new canvas, until the view draws again.

        Returns:
            bool: True if the canvas changed: the current view has to be created again on it.
        """
        size = self.canvas_size_for(self._window().get_size(), self.base_size)
        if size == self.canvas.get_size():
            self._update(None)
            return False
        old = self.canvas
        self.canvas = Surface(size)
        self.canvas.fill(old.get_at((0, 0)))
        self.canvas.blit(old, old.get_rect(center=self.canvas.get_rect().center))
        return True

    def map_event(self, event: Event) -> Event:
        """
        Convert the position of a mouse event from the window to the canvas. A mouse wheel has no
        position in pygame: it gets the one of the mouse, so a view knows what is under it (the
        position of the window would be outside its lists once the window is bigger than the canvas).

        Args:
            event (Event): The event received from pygame.

        Returns:
            Event: A copy with the canvas position for a mouse event, the same event otherwise.
        """
        if event.type not in _MOUSE_EVENTS:
            return event
        scale_x, scale_y = self._scale()
        attributes = dict(event.dict)
        x, y = pygame.mouse.get_pos() if event.type == pygame.MOUSEWHEEL else event.pos
        attributes["pos"] = (math.floor(x / scale_x), math.floor(y / scale_y))
        if "rel" in attributes:
            attributes["rel"] = (round(event.rel[0] / scale_x), round(event.rel[1] / scale_y))
        return Event(event.type, attributes)

    @staticmethod
    def _window() -> Surface:
        """The surface of the window, opened before install."""
        window = _display_surface()
        if window is None:
            raise RuntimeError("ResponsiveDisplay needs a window: call pygame.display.set_mode first.")
        return window

    def _scale(self) -> tuple[float, float]:
        """The window pixels for one canvas pixel, on each axis (almost the same: same shape)."""
        window_width, window_height = self._window().get_size()
        width, height = self.canvas.get_size()
        return window_width / width, window_height / height

    def _update(self, rectangle: UpdateArgument = None) -> None:
        """Scale the canvas to the window and push the window regions of the canvas regions."""
        window = self._window()
        pygame.transform.scale(self.canvas, window.get_size(), window)
        if window.get_size() != self._pushed_size:
            # A new window surface (after a resize) is not on screen yet: push all of it.
            self._pushed_size = window.get_size()
            self._original_update([window.get_rect()])  # a list: pygame-ce ignores update(None)
            return
        if rectangle is None:
            regions = [self.canvas.get_rect()]
        elif isinstance(rectangle, Rect):
            regions = [rectangle]
        else:
            regions = [Rect(region) for region in rectangle]
        scale_x, scale_y = self._scale()
        self._original_update([
            Rect(
                math.floor(region.left * scale_x),
                math.floor(region.top * scale_y),
                math.ceil(region.right * scale_x) - math.floor(region.left * scale_x),
                math.ceil(region.bottom * scale_y) - math.floor(region.top * scale_y),
            )
            for region in regions
        ])
