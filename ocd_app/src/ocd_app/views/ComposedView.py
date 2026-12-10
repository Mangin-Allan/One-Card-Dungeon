"""A view described by a tree of nodes, instead of drawing and routing the events itself."""

from __future__ import annotations

from abc import abstractmethod
from typing import TYPE_CHECKING

from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Node import Node
from ocd_app.ui.RootNode import RootNode
from ocd_app.views.AbcView import AbcView
from pygame.event import Event
from pygame.surface import Surface

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager


class ComposedView(AbcView):
    """
    A view that only describes its content: ``compose`` returns the tree of nodes, built once.

    Everything else is done by the tree: the layout from the size of the screen, the drawing,
    the routing of the events, and the regions to push (each node invalidates itself when its
    bound values change). After each event and each frame, the view pushes the dirty regions
    and nothing else; nothing is drawn while nothing changes.

    A concrete view creates its view model and what compose needs, then calls
    ``super().__init__`` (which composes, lays out and draws). When the view is replaced, the
    ``tasks`` of its ``view_model`` (if it has some) are cancelled: an answer that comes later
    is ignored.

    Attributes:
        root (RootNode): The root of the tree.

    Methods:
        compose(self) -> Node:
            Describe the content of the view.
    """

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        self.screen = screen
        self.navigation_manager = navigation_manager
        self._disposed = False
        self.root = RootNode(self.compose())
        self.root.arrange(screen.get_rect())
        self.root.take_dirty()  # the first drawing below shows everything
        super().__init__(screen, navigation_manager)

    @abstractmethod
    def compose(self) -> Node:
        """
        Describe the content of the view: called once, the tree then follows the view model.

        Returns:
            Node: The tree of the view; it fills the screen.
        """

    def handle_event(self, event: Event) -> None:
        """Give the event to the tree, then push what it changed."""
        if self._disposed:
            return
        self.root.dispatch_event(event)
        self._flush()

    def update(self, dt_ms: int) -> None:
        """Move the animated nodes forward, then push what they changed."""
        if self._disposed:
            return
        self.root.update(dt_ms)
        self._flush()

    def draw(self) -> None:
        """Draw the whole tree on the screen (in memory: refresh and refresh_rects push it)."""
        self.root.render(self.screen)

    def resize(self, screen: Surface) -> bool:
        """Lay the same tree out again on the new screen: the state of the nodes is kept."""
        self.screen = screen
        self.root.arrange(screen.get_rect())
        self.root.take_dirty()
        self.refresh()
        return True

    def dispose(self) -> None:
        """Cancel the bindings of the tree: the view is replaced, it must not draw anymore."""
        self._disposed = True
        self.root.dispose()
        tasks = getattr(getattr(self, "view_model", None), "tasks", None)
        if isinstance(tasks, Tasks):
            tasks.cancel()

    def _flush(self) -> None:
        # The event may have opened another view: this one must not draw over it.
        if self._disposed:
            return
        dirty = self.root.take_dirty()
        if dirty:
            self.refresh_rects(dirty)
