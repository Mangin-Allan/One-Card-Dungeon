from collections.abc import Callable

from ocd_app.services.FakeAuthService import FakeAuthService
from ocd_app.services.IAuthService import IAuthService
from ocd_app.services.Session import Session
from ocd_app.services.Themes import Theme
from ocd_app.views.AbcView import AbcView
from pygame import Surface

# Something that builds a view from the screen and the manager: a view class
# (``HomeView``), or a function giving extra arguments
# (``lambda screen, manager: EndGameView(screen, manager, won=True, level=2)``).
ViewFactory = Callable[[Surface, "NavigationManager"], AbcView]


class NavigationManager:
    """Hold the active view and replace it when navigating.

    The game loop calls the active view directly (current_view.handle_event, current_view.update).
    """
    
    current_view: AbcView
    screen: Surface
    theme: Theme
    session: Session
    auth: IAuthService

    def __init__(self, start_view: ViewFactory, screen: Surface, theme: Theme) -> None:
        """Initialize navigation with a starting view.

        Args:
            start_view: The view class (or factory) to instantiate initially.
            screen: The Pygame surface shared by all views.
            theme: The graphic charter shared by all views.
        """
        self.screen = screen
        self.theme = theme
        self.session = Session()
        self.auth = FakeAuthService()  # until the API exists
        self.current_view = start_view(self.screen, self)

    def goto(self, view: ViewFactory) -> None:
        """Replace the active view with a new view instance.

        Args:
            view: The view class (or factory) to instantiate and display.
        """
        self.current_view = view(self.screen, self)