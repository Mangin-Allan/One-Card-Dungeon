"""A place in the tree whose content is built again when a value of the view model changes."""

from __future__ import annotations

from collections.abc import Callable
from typing import Generic, TypeVar

from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Readable

T = TypeVar("T")


class Dynamic(Node, Generic[T]):
    """
    The content built from a value of the view model, built again when it changes.

    The tree of a view is built once; ``Dynamic`` is the exception, for a part whose shape
    depends on the view model: a popup that opens with its own view model, then closes::

        Dynamic(vm.profile_popup, lambda popup: None if popup is None else PopupHost(ProfilePopupView(theme, popup)))

    When the value changes, the old content is disposed (its bindings are cancelled) and the new
    one is placed in the rectangle: only what they draw is redrawn, not the whole rectangle.
    Prefer ``visible`` to show or hide a part that keeps its shape.

    Attributes:
        content (Node | None): The current content.
    """

    def __init__(
        self,
        source: Readable[T],
        build: Callable[[T], Node | None],
        *,
        width: int | None = None,
        height: int | None = None,
    ) -> None:
        """
        Create the place and its first content.

        Args:
            source (Readable[T]): The value the content is built from.
            build (Callable[[T], Node | None]): Builds the content from a value (None: nothing).
            width (int | None): The width asked to the parent.
            height (int | None): The height asked to the parent.
        """
        super().__init__(width=width, height=height)
        self._build = build
        self.bind(source, self._rebuild)

    @property
    def content(self) -> Node | None:
        """The current content."""
        return self.children[0] if self.children else None

    def _rebuild(self, value: T) -> None:
        root = self.root
        for old in self.children:
            old.invalidate_tree()
            old.dispose()
            old.parent = None
            if root is not None:
                root.detach(old)
        self.children = []
        new = self._build(value)
        if new is not None:
            new.parent = self
            self.children.append(new)
            if root is not None:
                root.attach(new)
                new.arrange(self.rect)
                new.invalidate_tree()
        if root is not None:
            root.request_hover_refresh()  # the mouse may now be over the new content
