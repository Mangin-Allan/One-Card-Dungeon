"""The root of a composed view: it collects what has to be redrawn and routes the events."""

from __future__ import annotations

import pygame
from ocd_app.ui.Node import Node
from pygame.event import Event
from pygame.rect import Rect

_MOUSE_EVENTS = (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL)


class RootNode(Node):
    """
    The root of the tree of a composed view.

    The nodes report to it what changed (``add_dirty``, ``request_layout``); the view asks it,
    once per event and once per frame, for the regions to push (``take_dirty``). So nothing is
    drawn nor pushed while nothing changes, whatever the size of the tree.

    It routes the events:
        - a mouse event goes to the topmost interactive node under the mouse, then bubbles up to
          its parents until one consumes it (or to the node that captured the mouse, for a drag);
          a wheel event without position goes where the mouse was seen last;
        - the root tracks the node under the mouse and tells it when the mouse enters or leaves it;
        - any other event (a key...) goes to all the nodes, topmost first, until one consumes it.

    Only the nodes marked ``animated`` receive ``update`` each frame.

    Methods:
        attach(self, node: Node) -> None:
            Register a node (and its descendants) added to the tree.
        detach(self, node: Node) -> None:
            Forget a node (and its descendants) taken out of the tree.
        add_dirty(self, rect: Rect) -> None:
            Mark a region to redraw.
        request_layout(self, node: Node) -> None:
            Place the children of a node again before the next drawing.
        request_hover_refresh(self) -> None:
            Find the node under the mouse again before the next drawing.
        take_dirty(self) -> list[Rect]:
            Do the pending layouts, then give and forget the regions to redraw.
        dispatch_event(self, event: Event) -> None:
            Route a pygame event to the nodes.
        capture(self, node: Node | None) -> None:
            Send all the mouse events to a node (a drag), or stop it with None.
        update(self, dt_ms: int) -> None:
            Move the animated nodes forward.
    """

    def __init__(self, content: Node) -> None:
        """
        Create the root of a tree.

        Args:
            content (Node): The tree described by the view.
        """
        self._dirty: list[Rect] = []
        self._layout_requests: list[Node] = []
        self._animated_nodes: list[Node] = []
        self._hovered_node: Node | None = None
        self._captured: Node | None = None
        self._mouse_position: tuple[int, int] | None = None
        self._hover_stale = False
        super().__init__()
        self._root = self
        self.add(content)

    # --- Tree -------------------------------------------------------------------------

    def attach(self, node: Node) -> None:
        """
        Register a node added to the tree, with its descendants.

        Args:
            node (Node): The node just added.
        """
        for descendant in node.walk():
            descendant._root = self  # the root owns the tree
            if descendant.animated:
                self.set_animated(descendant, True)

    def detach(self, node: Node) -> None:
        """
        Forget a node taken out of the tree, with its descendants: they are no longer updated,
        hovered nor capturing the mouse.

        Args:
            node (Node): The node just removed.
        """
        for descendant in node.walk():
            descendant._root = None
            self.set_animated(descendant, False)
            if descendant is self._hovered_node:
                self._hovered_node = None
            if descendant is self._captured:
                self._captured = None
        self._hover_stale = True

    def set_animated(self, node: Node, animated: bool) -> None:
        """Start or stop updating a node each frame."""
        if animated and node not in self._animated_nodes:
            self._animated_nodes.append(node)
        elif not animated and node in self._animated_nodes:
            self._animated_nodes.remove(node)

    def dispose(self) -> None:
        """Cancel every binding of the tree and forget the routing state: the view goes away."""
        super().dispose()
        self._animated_nodes.clear()
        self._hovered_node = None
        self._captured = None
        self._dirty.clear()
        self._layout_requests.clear()
        self._hover_stale = False

    # --- Invalidation -----------------------------------------------------------------

    def add_dirty(self, rect: Rect) -> None:
        """
        Mark a region to redraw. The empty regions are ignored.

        Args:
            rect (Rect): The region, in screen pixels.
        """
        if rect.width and rect.height:
            self._dirty.append(Rect(rect))

    def request_layout(self, node: Node) -> None:
        """
        Place the children of a node again before the next drawing.

        The sizes never depend on the content: a new layout only moves the children inside the
        rectangle of the node, so only that rectangle has to be redrawn.

        Args:
            node (Node): The node whose children moved, appeared or disappeared.
        """
        if node not in self._layout_requests:
            self._layout_requests.append(node)

    def request_hover_refresh(self) -> None:
        """Find the node under the mouse again before the next drawing (a node appeared under it)."""
        self._hover_stale = True

    def take_dirty(self) -> list[Rect]:
        """
        Do the pending layouts, then give the regions to redraw and forget them.

        Returns:
            list[Rect]: The regions changed since the last call (not merged: the view does it).
        """
        if self._layout_requests:
            requests, self._layout_requests = self._layout_requests, []
            for node in requests:
                node.invalidate()
                node.layout_children()
                node.invalidate()
            self._hover_stale = True  # a node may have moved under the mouse
        if self._hover_stale:
            self._hover_stale = False
            self._refresh_hover()
        dirty, self._dirty = self._dirty, []
        return dirty

    def arrange(self, rect: Rect) -> None:
        """Lay out the whole tree (first drawing, new screen): everything will be redrawn."""
        self._layout_requests.clear()
        super().arrange(rect)
        self._dirty = [Rect(self.rect)]
        self._refresh_hover()

    # --- Events -----------------------------------------------------------------------

    def dispatch_event(self, event: Event) -> None:
        """
        Route a pygame event to the nodes (see the class).

        Args:
            event (Event): The event, with positions in screen pixels.
        """
        if event.type not in _MOUSE_EVENTS:
            self.dispatch(event)
            return
        position: tuple[int, int] | None = getattr(event, "pos", None)
        if position is None:
            if event.type != pygame.MOUSEWHEEL:
                self.dispatch(event)
                return
            # A wheel event without position goes where the mouse was seen last.
            position = self._mouse_position
            if position is None:
                return
        self._mouse_position = position
        if event.type == pygame.MOUSEMOTION:
            self._refresh_hover()
        if self._captured is not None:
            self._captured.handle_event(event)
            return
        node = self.hit_test(position)
        while node is not None and not node.handle_event(event):
            node = node.parent

    def capture(self, node: Node | None) -> None:
        """
        Send all the mouse events to a node, wherever the mouse is (a drag), or stop with None.

        Args:
            node (Node | None): The node that follows the mouse, or None to release it.
        """
        self._captured = node

    def _refresh_hover(self) -> None:
        """Tell the nodes the mouse entered or left. Nothing is hovered during a capture."""
        if self._mouse_position is None:
            return
        target = None if self._captured is not None else self.hit_test(self._mouse_position)
        if target is self._hovered_node:
            return
        if self._hovered_node is not None:
            self._hovered_node.set_hovered(False)
        self._hovered_node = target
        if target is not None:
            target.set_hovered(True)

    # --- Animations -------------------------------------------------------------------

    def update(self, dt_ms: int) -> None:
        """
        Move the animated nodes forward (a copy: a node may stop its animation meanwhile).

        Args:
            dt_ms (int): The time since the last frame, in milliseconds.
        """
        for node in tuple(self._animated_nodes):
            # Still animated: an update may have stopped another one, or left the view (disposed).
            if node.visible and node in self._animated_nodes:
                node.update(dt_ms)
