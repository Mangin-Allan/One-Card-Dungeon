"""The node that shows a popup view in the tree of a screen."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ocd_app.ui.Align import Align
from ocd_app.ui.controls.Modal import Modal
from ocd_app.ui.controls.Veil import Veil
from ocd_app.ui.Node import Node

if TYPE_CHECKING:
    from ocd_app.views.PopupView import PopupView


class PopupHost(Modal):
    """
    The link between a ``PopupView`` and the tree of a screen: the content of the popup is
    centered over a ``Modal`` layer, so the screen under it no longer reacts. With ``veil=True``,
    the screen is also darkened under the popup (the pause menu, the end of the game...).

    When the host leaves the tree (a ``Dynamic`` replaces it, or the screen goes away), the
    bindings of the popup are cancelled with the tree, then the popup is disposed: the tasks of its
    view model are cancelled. Put it in a ``Dynamic`` that follows the popup view model of the
    screen, after the ``Shortcut`` of the screen (the popup receives the keys first)::

        Dynamic(vm.profile_popup, lambda popup: None if popup is None else PopupHost(ProfilePopupView(theme, popup)))

    Attributes:
        view (PopupView[Any]): The popup shown.
    """

    def __init__(self, view: PopupView[Any], *, veil: bool = False) -> None:
        """
        Show a popup.

        Args:
            view (PopupView[Any]): The popup; its content keeps its size and is centered.
            veil (bool): Whether the screen is darkened under the popup.
        """
        self.view = view
        content: Node = Align(view.content)
        if veil:
            content = Node(children=[Veil(view.theme), content])
        super().__init__(content)

    def on_disposed(self) -> None:
        """The host left the tree: release the popup."""
        self.view.dispose()
