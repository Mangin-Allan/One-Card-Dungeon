"""An empty node that takes space in a layout."""

from ocd_app.ui.Node import Node, Prop


class Spacer(Node):
    """
    An empty node: with a height, a fixed space; without one, it takes the remaining space of a column
    (of a row, without a width).
    """

    def __init__(self, *, width: int | None = None, height: int | None = None, visible: Prop[bool] = True) -> None:
        super().__init__(width=width, height=height, visible=visible)
