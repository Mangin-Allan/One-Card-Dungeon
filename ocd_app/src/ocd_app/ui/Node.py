"""The base of every element of a composed view: a rectangle that draws itself and its children."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, TypeVar

from ocd_app.ui.Observable import Readable, Subscription
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

if TYPE_CHECKING:
    from ocd_app.ui.RootNode import RootNode

T = TypeVar("T")
N = TypeVar("N", bound="Node")

# A property of a control: a fixed value, or a value of the view model it follows.
Prop = T | Readable[T]


class Node:
    """
    An element of a composed view: a rectangle, the children drawn over it, and what it does.

    The tree is built once (like a XAML page); afterwards only the properties of the nodes change,
    through their bindings to the view model. A node never pushes pixels itself: it calls
    ``invalidate`` and the root pushes all the dirty regions once per event or frame.

    Lifecycle of a node:
        1. built with its children (``Node(children=[...])``), bindings set in the constructor;
        2. ``arrange(rect)``: its parent gives it its rectangle, it places its children;
        3. ``render``/``dispatch``/``update`` while the view is shown;
        4. ``dispose()`` when the view goes away: every binding is cancelled, then ``on_disposed``
           lets each node release the rest (the popup view of a ``PopupHost``).

    Attributes:
        parent (Node | None): The node that contains this one.
        children (list[Node]): The nodes drawn over this one, in drawing order.
        rect (Rect): Its position and size on the screen, given by its parent in arrange.
        width (int | None): The width it asks to its parent (None: the parent decides).
        height (int | None): The height it asks to its parent (None: the parent decides).
        interactive (bool): Whether the mouse targets it (hover, clicks). A non interactive node,
            a label for instance, lets the mouse through to what is under it.
        packs_children (bool): Whether its layout depends on which children are shown (Column,
            Row): showing or hiding a child then places the others again.
        hovered (bool): Whether the mouse is over it (interactive nodes only, set by the root).
    """

    interactive: bool = False
    packs_children: bool = False  # True for the layouts that give the space of a hidden child to the others

    def __init__(
        self,
        *,
        children: Iterable[Node] = (),
        width: int | None = None,
        height: int | None = None,
        visible: Prop[bool] = True,
    ) -> None:
        """
        Create a node.

        Args:
            children (Iterable[Node]): The nodes drawn over this one, in drawing order.
            width (int | None): The width asked to the parent (None: the parent decides).
            height (int | None): The height asked to the parent (None: the parent decides).
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        self.parent: Node | None = None
        self.children: list[Node] = []
        self.rect = Rect(0, 0, 0, 0)
        self.width = width
        self.height = height
        self.hovered = False
        self._visible = True
        self._animated = False
        self._root: RootNode | None = None  # set when the node is attached to a view
        self._subscriptions: list[Subscription] = []
        for child in children:
            self.add(child)
        self.bind_prop(visible, self._set_visible)

    # --- Tree -------------------------------------------------------------------------

    def add(self, child: N) -> N:
        """
        Add a child, drawn over the previous ones.

        Args:
            child (N): The node to add.

        Returns:
            N: The same node, to keep a reference in one line (``self.title = self.add(Label(...))``).
        """
        child.parent = self
        self.children.append(child)
        if self._root is not None:
            self._root.attach(child)
            self.invalidate_layout()
        return child

    @property
    def root(self) -> RootNode | None:
        """The root of the tree, or None while the node is not in a view yet (kept, not searched)."""
        return self._root

    def walk(self) -> Iterable[Node]:
        """This node and all its descendants, parents first."""
        yield self
        for child in self.children:
            yield from child.walk()

    # --- Bindings ---------------------------------------------------------------------

    def bind(self, source: Readable[T], apply: Callable[[T], None]) -> None:
        """
        Apply a value of the view model now and each time it changes, until the node is disposed.

        Args:
            source (Readable[T]): The value followed.
            apply (Callable[[T], None]): Updates the node with a value (and invalidates it).
        """
        self._subscriptions.append(source.subscribe(apply))
        apply(source.value)

    def bind_prop(self, prop: Prop[T], apply: Callable[[T], None]) -> None:
        """
        Apply a property given as a fixed value or as a value to follow.

        Args:
            prop (Prop[T]): The fixed value, or the value of the view model to follow.
            apply (Callable[[T], None]): Updates the node with a value.
        """
        if isinstance(prop, Readable):
            self.bind(prop, apply)  # pyright: ignore[reportUnknownArgumentType]
        else:
            apply(prop)

    def dispose(self) -> None:
        """Cancel the bindings of this node and of its descendants, then tell each of them
        (``on_disposed``): the view goes away, or a ``Dynamic`` replaces its content."""
        for node in self.walk():
            for subscription in node._subscriptions:
                subscription.cancel()
            node._subscriptions.clear()
            node.on_disposed()

    def on_disposed(self) -> None:
        """Called by ``dispose`` on each node of the subtree, once its bindings are cancelled:
        release what the node holds besides them (nothing by default)."""

    # --- Layout -----------------------------------------------------------------------

    def arrange(self, rect: Rect) -> None:
        """
        Take the rectangle given by the parent, then place the children in it.

        Args:
            rect (Rect): The position and size of the node, in screen pixels.
        """
        self.rect = Rect(rect)
        self.on_arranged()
        self.layout_children()

    def on_arranged(self) -> None:
        """Called when the node has a new rectangle, before its children are placed (nothing by default)."""

    def layout_children(self) -> None:
        """Place the children. By default each child takes the whole rectangle (they are stacked)."""
        for child in self.children:
            child.arrange(self.rect)

    def invalidate_layout(self) -> None:
        """Place the children again before the next drawing (one of them appeared, disappeared...)."""
        root = self.root
        if root is not None:
            root.request_layout(self)

    # --- Visibility -------------------------------------------------------------------

    @property
    def visible(self) -> bool:
        """Whether the node and its children are drawn and receive events."""
        return self._visible

    @visible.setter
    def visible(self, visible: bool) -> None:
        self._set_visible(visible)

    def _set_visible(self, visible: bool) -> None:
        if visible == self._visible:
            return
        self.invalidate_tree()  # what it drew (nothing while hidden)
        self._visible = visible
        self.invalidate_tree()  # what it draws now
        if self.parent is not None and self.parent.packs_children:
            self.parent.invalidate_layout()  # the other children take or give its space
        root = self.root
        if root is not None:
            root.request_hover_refresh()  # the mouse may be over what appeared, or over what is hidden

    # --- Drawing ----------------------------------------------------------------------

    def bounds(self) -> Rect:
        """The region the node draws in: its rectangle, or more (a shadow, a text wider than it)."""
        return self.rect

    def invalidate(self) -> None:
        """Redraw the node at the next flush: its region will be pushed to the display."""
        root = self.root
        if root is not None:
            root.add_dirty(self.bounds())

    def invalidate_tree(self) -> None:
        """
        Redraw everything the node and its shown descendants draw (it appears, moves or goes away).

        Finer than ``invalidate`` on a large container: only the regions of the nodes that draw
        something are pushed, not the whole rectangle of a container (an ``Align`` over the
        whole screen draws nothing).
        """
        if not self._visible:
            return
        if self.draws_itself:
            self.invalidate()
        for child in self.children:
            child.invalidate_tree()

    @property
    def draws_itself(self) -> bool:
        """Whether the node draws something itself (its class replaces draw), or only holds children."""
        return type(self).draw is not Node.draw

    def render(self, surface: Surface) -> None:
        """Draw the node, then its children over it (nothing if it is hidden)."""
        if not self._visible:
            return
        self.draw(surface)
        for child in self.children:
            child.render(surface)

    def draw(self, surface: Surface) -> None:
        """Draw the node itself, under its children (nothing by default: a container)."""

    # --- Events -----------------------------------------------------------------------

    def hit_test(self, position: tuple[int, int]) -> Node | None:
        """
        The topmost interactive node at a position, among this one and its descendants.

        Args:
            position (tuple[int, int]): The position of the mouse, in screen pixels.

        Returns:
            Node | None: The node under the mouse, or None.
        """
        if not self._visible or not self.rect.collidepoint(position):
            return None
        for child in reversed(self.children):
            target = child.hit_test(position)
            if target is not None:
                return target
        return self if self.interactive else None

    def dispatch(self, event: Event) -> bool:
        """
        Give an event that has no position (a key...) to the children, topmost first, then to this node.

        Returns:
            bool: True if a node consumed the event.
        """
        if not self._visible:
            return False
        for child in reversed(self.children):
            if child.dispatch(event):
                return True
        return self.handle_event(event)

    def handle_event(self, event: Event) -> bool:
        """
        React to an event: a mouse event under the node (it bubbles up to the parents
        until one consumes it), or an event without position.

        Returns:
            bool: True if the event is consumed (nothing by default).
        """
        return False

    def set_hovered(self, hovered: bool) -> None:
        """Called by the root when the mouse enters or leaves the node (interactive nodes only)."""
        if hovered == self.hovered:
            return
        self.hovered = hovered
        self.on_hover_changed()

    def on_hover_changed(self) -> None:
        """Called when hovered changed (nothing by default)."""

    # --- Animations -------------------------------------------------------------------

    @property
    def animated(self) -> bool:
        """Whether the node receives update(dt_ms) each frame. Only animated nodes are updated."""
        return self._animated

    @animated.setter
    def animated(self, animated: bool) -> None:
        self._animated = animated
        root = self.root
        if root is not None:
            root.set_animated(self, animated)

    def update(self, dt_ms: int) -> None:
        """Move the animation forward and invalidate what changed (animated nodes only)."""
