"""The navigation between the screens of the application."""

from collections.abc import Callable

from ocd_app.services.Themes import Theme
from ocd_app.views.AbcView import AbcView
from pygame.surface import Surface

# Something that builds a view from the screen and the manager: a view class
# (``HomeView``), or a function giving extra arguments
# (``lambda screen, manager: EndGameView(screen, manager, won=True, level=2)``).
ViewFactory = Callable[[Surface, "NavigationManager"], AbcView]


class NavigationManager:
    """
    Hold the active view and replace it when navigating.

    The game loop calls the active view directly (current_view.handle_event, current_view.update).

    Attributes:
        current_view (AbcView): The view shown.
        screen (Surface): The surface shared by all the views.
        theme (Theme): The graphic charter shared by all the views.

    Methods:
        goto(self, view: ViewFactory) -> None:
            Replace the active view.
        set_screen(self, screen: Surface) -> None:
            Use a new screen when the window changed shape.
    """
    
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
        self._current_factory = start_view
        self.current_view = start_view(self.screen, self)

    def goto(self, view: ViewFactory) -> None:
        """Replace the active view with a new view instance.

        Args:
            view: The view class (or factory) to instantiate and display.
        """
        self._current_factory = view
        previous = self.current_view
        previous.dispose()  # before the new view: it may subscribe to the same view model
        self.current_view = view(self.screen, self)

    def set_screen(self, screen: Surface) -> None:
        """Use a new screen (the window changed shape). The current view adapts to it if it can,
        otherwise it is created again on it.

        Args:
            screen: The new Pygame surface shared by all views.
        """
        self.screen = screen
        if not self.current_view.resize(screen):
            self.current_view.dispose()
            self.current_view = self._current_factory(self.screen, self)