"""Drive the app like a player, for the functional tests: real views, real navigation, no window.

Every interaction goes through RedrawCheck.play: besides the scenario, each step checks that
the views push to the display every pixel they change. As in the game loop, what a step leaves for
the next frame (Tasks.later, the answers of the other threads) runs after it.
"""

import pygame
from ocd_app.managers.NavigationManager import NavigationManager, ViewFactory
from ocd_app.services.RedrawCheck import UpdateSpy, key, motion, play
from ocd_app.services.RedrawCheck import click as click_event
from ocd_app.services.Themes import Theme
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.views.ComposedView import ComposedView
from pygame import Surface
from pygame.event import Event

FRAME_MS = 16  # one frame at 60 fps, as the game loop


class AppDriver:
    """
    The app started on a view, and the actions of a player on it.

    Attributes:
        screen (Surface): The display surface (dummy video driver).
        navigation (NavigationManager): The navigation of the app.
    """

    def __init__(self, screen: Surface, start_view: ViewFactory) -> None:
        """
        Start the app on a view.

        Args:
            screen (Surface): The display surface.
            start_view (ViewFactory): The first view shown.
        """
        self.screen = screen
        self.navigation = NavigationManager(start_view, screen, Theme())

    @property
    def view(self) -> ComposedView:
        """The view shown now."""
        return self.navigation.current_view

    def send(self, *events: Event) -> None:
        """Send events to the view shown, checking its redraws; what each one left for the next frame runs after it."""
        with UpdateSpy(self.screen) as spy:
            for event in events:
                play(self.view, spy, [event])  # one by one: the view may change between two events
                MainThreadExecutor.run_pending()

    def click(self, position: tuple[int, int]) -> None:
        """Move the mouse to a position, then click (a player always hovers before clicking)."""
        self.send(motion(position), click_event(position))

    def press(self, key_code: int) -> None:
        """Press a key."""
        self.send(key(key_code))

    def wait(self, duration_ms: int) -> None:
        """Let the time pass, frame by frame, as the game loop does."""
        for _ in range(duration_ms // FRAME_MS + 1):
            MainThreadExecutor.run_pending()
            self.view.update(FRAME_MS)


def quit_requested() -> bool:
    """Tell whether the app was asked to close (a QUIT event is waiting)."""
    return bool(pygame.event.get(pygame.QUIT))
