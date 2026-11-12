from ocd_app.services.Themes import Theme
from ocd_app.views.AbcView import AbcView
from pygame import Surface
from pygame.event import Event


class NavigationManager:
    """Manage the active view and route events to it."""
    
    current_view: AbcView
    screen: Surface
    theme: Theme
    
    def __init__(self, start_view: type[AbcView], screen: Surface) -> None:
        """Initialize navigation with a starting view.

        Args:
            start_view: The view class to instantiate initially.
            screen: The Pygame surface shared by all views.
        """
        self.screen = screen
        self.theme = Theme()
        self.current_view = start_view(self.screen, self)

    def goto(self, view: type[AbcView]) -> None:
        """Replace the active view with a new view instance.

        Args:
            view: The view class to instantiate and display.
        """
        self.current_view = view(self.screen, self)

    def update(self) -> None:
        """Let the active view do its per-frame work (called once per frame)."""
        self.current_view.update()

    def handle_event(self, event: Event) -> None:
        """Forward an event to the currently active view.

        Args:
            event: The Pygame event to forward.
        """
        self.current_view.handle_event(event)