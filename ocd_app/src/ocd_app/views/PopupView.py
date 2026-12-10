"""A popup with its own view model, described by a tree of nodes: the ComposedView of a popup."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from ocd_app.services.Themes import Theme
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Node import Node

VM = TypeVar("VM")


class PopupView(ABC, Generic[VM]):
    """
    A popup described like a ``ComposedView``: ``compose`` returns its tree, built once, which then
    follows the view model.

    A popup is not a screen: it does not own the display and the ``NavigationManager`` does not
    know it. A ``PopupHost`` places it in the tree of the screen that shows it, usually as the
    content of a ``Dynamic`` that follows the popup view model of the screen::

        Dynamic(vm.profile_popup, lambda popup: None if popup is None else PopupHost(ProfilePopupView(theme, popup)))

    A concrete popup creates what compose needs, then calls ``super().__init__`` (which composes).
    When the popup leaves the tree, the ``tasks`` of its ``view_model`` (if it has some) are
    cancelled: an answer that comes later is ignored.

    Attributes:
        theme (Theme): The graphic charter.
        view_model (VM): The state and the actions of the popup.
        content (Node): The tree given by compose.

    Methods:
        compose(self) -> Node:
            Describe the content of the popup.
        dispose(self) -> None:
            Release the popup: it left the tree.
    """

    def __init__(self, theme: Theme, view_model: VM) -> None:
        """
        Create the popup and its tree.

        Args:
            theme (Theme): The graphic charter.
            view_model (VM): The state and the actions of the popup.
        """
        self.theme = theme
        self.view_model = view_model
        self.content: Node = self.compose()

    @abstractmethod
    def compose(self) -> Node:
        """
        Describe the content of the popup: called once, the tree then follows the view model.

        Returns:
            Node: The panel of the popup, with its width and height (the host centers it).
        """

    def dispose(self) -> None:
        """Cancel the ``tasks`` of the view model: the popup left the tree (``PopupHost``), which
        has already cancelled the bindings of its nodes."""
        tasks = getattr(self.view_model, "tasks", None)
        if isinstance(tasks, Tasks):
            tasks.cancel()
