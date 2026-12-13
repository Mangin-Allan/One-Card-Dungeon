"""A layer that keeps the screen under it from receiving anything (under a popup)."""

from __future__ import annotations

from ocd_app.ui.Node import Node, Prop
from pygame.event import Event


class Modal(Node):
    """
    An invisible layer over the whole screen, with its content (a popup) on it, or nothing.

    The content receives the events as usual; the layer takes all the others: a click beside the
    popup does nothing, and a key the popup does not use (Escape...) does not reach the screen.
    It draws nothing: when it appears, only its content is redrawn. Without content, it only
    makes the screen wait (a file dialog is open...); ``Loading`` is one that draws a veil.
    """

    interactive = True

    def __init__(self, content: Node | None = None, *, visible: Prop[bool] = True) -> None:
        """
        Create the layer.

        Args:
            content (Node | None): What is shown on the layer (a popup, placed with an ``Align``), if any.
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        super().__init__(children=() if content is None else [content], visible=visible)

    def handle_event(self, event: Event) -> bool:
        """Every event that reaches the layer stops there."""
        return True
