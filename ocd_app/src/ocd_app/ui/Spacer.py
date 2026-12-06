"""An empty node that takes space in a layout."""

from ocd_app.ui.Node import Node


class Spacer(Node):
    """
    An empty node: with a height, a fixed space; without one, it takes the remaining space of a column.
    """

    def __init__(self, *, width: int | None = None, height: int | None = None) -> None:
        super().__init__(width=width, height=height)
