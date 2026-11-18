"""A debug view: it prints the events it gets and changes color at each one."""

from random import randint

from ocd_app.views.AbcView import AbcView
from pygame.event import Event


class TemporaryView(AbcView):
    """
    A debug view, to check the navigation and the redraw: each event is printed and opens a new one.

    Methods:
        handle_event(self, event: Event) -> None:
            Print the event, then open a new TemporaryView.
        draw(self) -> None:
            Fill the screen with a random color.
    """

    def handle_event(self, event: Event) -> None:
        """
        Print the event, then open a new TemporaryView.

        Args:
            event (Event): The Pygame event received.
        """
        print(event)
        self.navigation_manager.goto(TemporaryView)

    def draw(self) -> None:
        """Fill the screen with a random color."""
        self.screen.fill((randint(0,255), randint(0,255), randint(0,255)))