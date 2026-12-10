"""The base class of every screen of the application."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from typing import TYPE_CHECKING

import pygame
from ocd_app.components.PixelFrame import PixelFrame
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager

RectLike = Rect | tuple[int, int, int, int]


class AbcView(ABC):
    """
    Define the common interface and rendering lifecycle for a view.

    A view receives the display surface and the navigation manager it can use
    to switch to another view. It is drawn immediately after initialization,
    and concrete views must implement event handling and drawing.

    Attributes:
        screen (Surface): The surface on which the view is drawn.
        navigation_manager (NavigationManager): The manager used to change view.

    Methods:
        refresh(self) -> None:
            Redraw and push the whole screen.
        refresh_rects(self, rects: Iterable[RectLike]) -> None:
            Redraw and push only some regions.
        update(self, dt_ms: int) -> None:
            Move the animations forward (nothing by default).
        resize(self, screen: Surface) -> bool:
            Adapt the view to a screen of another shape (nothing by default).
        dispose(self) -> None:
            Release what the view holds, when it is replaced (nothing by default).
        _draw_decor(self) -> None:
            Draw the background shared by the full screen views: the frame and its corner decorations.
        handle_event(self, event: Event) -> None:
            Handle a Pygame event.
        draw(self) -> None:
            Render the view.
    """

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """Create a view and render its initial state.

        Args:
            screen: The Pygame surface on which the view is displayed.
            navigation_manager: The manager responsible for changing views.
        """
        self.screen = screen
        self.navigation_manager = navigation_manager
        self.refresh()

    def refresh(self) -> None:
        """Redraw the whole view and push the result to the display.

        Only for the first draw or a change of the whole screen: for a local change,
        use refresh_rects, which redraws and pushes only the changed regions.
        """
        self.draw()
        pygame.display.update(self.screen.get_rect())

    def refresh_rects(self, rects: Iterable[RectLike]) -> None:
        """Redraw the view and push only the changed regions to the display.

        The expensive part is sending pixels to the window, so only the changed
        regions are sent. The view itself is drawn again in memory without any
        clip (under 0.5 ms for the menus): with a clip, pygame 2.6 draws rect
        outlines (draw.rect with a width) and lines with different pixels than
        without, which would leave artefacts at the border of the regions.

        Args:
            rects: The regions that changed, in screen pixels. Empty or off-screen
                regions are ignored, overlapping ones are merged.
        """
        dirty = self._merge_rects(rects)
        if not dirty:
            return
        self.draw()
        pygame.display.update(
            [(rect.x, rect.y, rect.width, rect.height) for rect in dirty]
        )

    def _merge_rects(self, rects: Iterable[RectLike]) -> list[Rect]:
        """Clip the regions to the screen, drop the empty ones and merge the overlapping ones."""
        screen_rect = self.screen.get_rect()
        merged: list[Rect] = []
        for candidate in rects:
            rect = Rect(candidate).clip(screen_rect)
            if not rect.width or not rect.height:
                continue
            # Absorb every region the new one overlaps, until no overlap is left.
            overlapping = rect.collidelist(merged)
            while overlapping != -1:
                rect.union_ip(merged.pop(overlapping))
                overlapping = rect.collidelist(merged)
            merged.append(rect)
        return merged

    def update(self, dt_ms: int) -> None:
        """Move the animations of the view forward. Called once per frame by the game loop.

        Does nothing by default. A view with an animation overrides it and calls
        refresh_rects with the regions that changed (and nothing when nothing changed).

        Args:
            dt_ms: The time since the last frame, in milliseconds.
        """

    def resize(self, screen: Surface) -> bool:
        """Adapt the view to a new screen of another shape, keeping its state.

        Does nothing by default: the view is then created again on the new screen, which loses
        what is not in its view model. A view with such a state (an animation...) overrides it.

        Args:
            screen: The new surface on which the view is displayed.

        Returns:
            bool: True if the view adapted itself, False to be created again.
        """
        return False

    def dispose(self) -> None:
        """Release what the view holds (subscriptions...): it is replaced by another view.

        Called by the NavigationManager. Does nothing by default.
        """

    def _draw_decor(self) -> None:
        """Draw the background shared by the full screen views: the charcoal fill, then the frame
        of the whole screen with its decorations in each corner."""
        theme = self.navigation_manager.theme
        self.screen.fill(theme.CHARBON)
        PixelFrame(self.screen.get_rect(), theme).draw(self.screen)

    @abstractmethod
    def handle_event(self, event: Event) -> None:
        """Handle a Pygame event received by the active view.

        Args:
            event: The Pygame event to process.
        """

    @abstractmethod
    def draw(self) -> None:
        """Render the view's current state to the display surface."""
