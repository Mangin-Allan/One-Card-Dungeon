from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

import pygame
from pygame import Surface
from pygame.event import Event

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager


class AbcView(ABC):
    """Define the common interface and rendering lifecycle for a view.

    A view receives the display surface and the navigation manager it can use
    to switch to another view. It is drawn immediately after initialization,
    and concrete views must implement event handling and drawing.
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
        """Redraw the view and push the result to the display."""
        self.draw()
        pygame.display.update(self.screen.get_rect())

    def update(self) -> None:
        """Run once per frame, between event batches. Does nothing by default."""

    @abstractmethod
    def handle_event(self, event: Event) -> None:
        """Handle a Pygame event received by the active view.

        Args:
            event: The Pygame event to process.
        """

    @abstractmethod
    def draw(self) -> None:
        """Render the view's current state to the display surface."""
