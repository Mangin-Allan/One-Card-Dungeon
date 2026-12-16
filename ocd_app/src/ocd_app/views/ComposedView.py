"""The base class of every screen: a view described by a tree of nodes."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from typing import TYPE_CHECKING

import pygame
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Node import Node
from ocd_app.ui.RootNode import RootNode
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager

RectLike = Rect | tuple[int, int, int, int]


class ComposedView(ABC):
    """
    A screen that only describes its content: ``compose`` returns the tree of nodes, built once.

    Everything else is done by the tree: the layout from the size of the screen, the drawing,
    the routing of the events, and the regions to push (each node invalidates itself when its
    bound values change). After each event and each frame, the view pushes the dirty regions
    and nothing else; nothing is drawn while nothing changes.

    A concrete view creates its view model and what compose needs, then calls
    ``super().__init__`` (which composes, lays out and draws). When the view is replaced, the
    ``tasks`` of its ``view_model`` (if it has some) are cancelled: an answer that comes later
    is ignored.

    Attributes:
        screen (Surface): The surface on which the view is drawn.
        navigation_manager (NavigationManager): The manager used to change view.
        root (RootNode): The root of the tree.

    Methods:
        compose(self) -> Node:
            Describe the content of the view.
        handle_event(self, event: Event) -> None:
            Give a Pygame event to the tree.
        update(self, dt_ms: int) -> None:
            Move the animated nodes forward.
        draw(self) -> None:
            Draw the whole tree.
        refresh(self) -> None:
            Draw the whole tree and push the whole screen.
        refresh_rects(self, rects: Iterable[RectLike]) -> None:
            Draw the whole tree and push only some regions.
        resize(self, screen: Surface) -> None:
            Lay the tree out again on a screen of another shape.
        dispose(self) -> None:
            Release what the view holds, when it is replaced.
    """

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """
        Compose the tree, lay it out on the screen and draw it.

        Args:
            screen (Surface): The Pygame surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager responsible for changing views.
        """
        self.screen = screen
        self.navigation_manager = navigation_manager
        self._disposed = False
        self.root = RootNode(self.compose())
        self.root.arrange(screen.get_rect())
        self.root.take_dirty()  # the first drawing below shows everything
        self.refresh()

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
        """
        Move the animated nodes forward, then push what they changed. Called once per frame.

        Args:
            dt_ms (int): The time since the last frame, in milliseconds.
        """
        if self._disposed:
            return
        self.root.update(dt_ms)
        self._flush()

    def draw(self) -> None:
        """Draw the whole tree on the screen (in memory: refresh and refresh_rects push it)."""
        self.root.render(self.screen)

    def resize(self, screen: Surface) -> None:
        """
        Lay the same tree out again on a screen of another shape: the state of the nodes is kept.

        Args:
            screen (Surface): The new surface on which the view is displayed.
        """
        self.screen = screen
        self.root.arrange(screen.get_rect())
        self.root.take_dirty()
        self.refresh()

    def dispose(self) -> None:
        """Cancel the bindings of the tree: the view is replaced, it must not draw anymore."""
        self._disposed = True
        self.root.dispose()
        tasks = getattr(getattr(self, "view_model", None), "tasks", None)
        if isinstance(tasks, Tasks):
            tasks.cancel()

    def refresh(self) -> None:
        """Draw the whole tree and push the whole screen.

        Only for the first draw or a new screen: after an event or a frame, only the
        changed regions are pushed (refresh_rects).
        """
        self.draw()
        pygame.display.update(self.screen.get_rect())

    def refresh_rects(self, rects: Iterable[RectLike]) -> None:
        """Draw the whole tree and push only the changed regions to the display.

        Only the changed regions are sent to the window: a button costs about
        0.1 ms to send, the whole window up to 0.85 ms (see the costs in the UI
        README). The tree itself is drawn again in memory without any clip
        (under 0.5 ms for the menus, under 1 ms for the game): with a clip,
        pygame-ce 2.5.8 draws rect outlines (draw.rect with a width) and
        antialiased lines (draw.aaline) with different pixels than without,
        which would leave artefacts at the border of the regions.

        Args:
            rects (Iterable[RectLike]): The regions that changed, in screen pixels. Empty or
                off-screen regions are ignored, overlapping ones are merged.
        """
        dirty = self._merge_rects(rects)
        if not dirty:
            return
        self.draw()
        pygame.display.update([(rect.x, rect.y, rect.width, rect.height) for rect in dirty])

    def _flush(self) -> None:
        # The event may have opened another view: this one must not draw over it.
        if self._disposed:
            return
        self.refresh_rects(self.root.take_dirty())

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
