"""Drive the app like a player, for the functional tests: real views, real navigation, no window.

Every interaction goes through RedrawCheck.play: besides the scenario, each step checks that
the views push to the display every pixel they change.
"""

from collections.abc import Iterator

import pygame
from ocd_app.components.Button import Button
from ocd_app.managers.NavigationManager import NavigationManager, ViewFactory
from ocd_app.services.RedrawCheck import UpdateSpy, click, key, motion, play
from ocd_app.services.Themes import Theme
from ocd_app.views.AbcView import AbcView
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
    def view(self) -> AbcView:
        """The view shown now."""
        return self.navigation.current_view

    def send(self, *events: Event) -> None:
        """Send events to the view shown, checking its redraws."""
        with UpdateSpy(self.screen) as spy:
            for event in events:
                play(self.view, spy, [event])  # one by one: the view may change between two events

    def click_at(self, position: tuple[int, int]) -> None:
        """Move the mouse to a position, then click (a player always hovers before clicking)."""
        self.send(motion(position), click(position))

    def click(self, label: str) -> None:
        """Click the enabled button of the view that shows this label."""
        self.click_at(self.button(label).rect.center)

    def press(self, key_code: int) -> None:
        """Press a key."""
        self.send(key(key_code))

    def wait(self, duration_ms: int) -> None:
        """Let the time pass, frame by frame, as the game loop does."""
        for _ in range(duration_ms // FRAME_MS + 1):
            self.view.update(FRAME_MS)

    def button(self, label: str) -> Button:
        """
        Find the enabled button of the view that shows this label (case ignored).

        Raises:
            AssertionError: If the view has no such button.
        """
        for button in self.buttons():
            if button.enabled and button.label.lower() == label.lower():
                return button
        labels = sorted({button.label for button in self.buttons()})
        raise AssertionError(f"no enabled button {label!r} in {type(self.view).__name__}: {labels}")

    def buttons(self) -> list[Button]:
        """Every button the view exposes, alone or in a list or a dict."""
        found: list[Button] = []
        values = list(vars(self.view).values())
        if isinstance(getattr(type(self.view), "buttons", None), property):
            values.append(self.view.buttons)
        for value in values:
            found.extend(self._buttons_in(value))
        return list(dict.fromkeys(found))  # same button reachable twice: kept once

    @staticmethod
    def _buttons_in(value: object) -> Iterator[Button]:
        """The buttons in an attribute of the view."""
        if isinstance(value, Button):
            yield value
        elif isinstance(value, dict):
            yield from (item for item in value.values() if isinstance(item, Button))  # type: ignore[union-attr]
        elif isinstance(value, list | tuple):
            yield from (item for item in value if isinstance(item, Button))  # type: ignore[union-attr]


def quit_requested() -> bool:
    """Tell whether the app was asked to close (a QUIT event is waiting)."""
    return bool(pygame.event.get(pygame.QUIT))
