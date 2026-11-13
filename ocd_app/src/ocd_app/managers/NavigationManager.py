from collections.abc import Callable

from ocd_app.services.Themes import Theme
from ocd_app.views.AbcView import AbcView
from pygame import Surface
from pygame.event import Event

# Something that builds a view from the screen and the manager: a view class
# (``HomeView``), or a function giving extra arguments
# (``lambda screen, manager: EndGameView(screen, manager, won=True, level=2)``).
ViewFactory = Callable[[Surface, "NavigationManager"], AbcView]


class NavigationManager:
    """Manage the active view and route events to it."""
    
    current_view: AbcView
    screen: Surface
    theme: Theme
    
    def __init__(self, start_view: ViewFactory, screen: Surface, theme: Theme) -> None:
        """Initialize navigation with a starting view.

        Args:
            start_view: The view class (or factory) to instantiate initially.
            screen: The Pygame surface shared by all views.
            theme: The graphic charter shared by all views.
        """
        self.screen = screen
        self.theme = theme
        self.current_view = start_view(self.screen, self)

    def goto(self, view: ViewFactory) -> None:
        """Replace the active view with a new view instance.

        Args:
            view: The view class (or factory) to instantiate and display.
        """
        self.current_view = view(self.screen, self)

    def handle_event(self, event: Event) -> None:
        """Forward an event to the currently active view.

        Args:
            event: The Pygame event to forward.
        """
        self.current_view.handle_event(event)

    def update(self, dt_ms: int) -> None:
        """Move the animations of the active view forward, once per frame.

        Args:
            dt_ms: The time since the last frame, in milliseconds.
        """
        self.current_view.update(dt_ms)
