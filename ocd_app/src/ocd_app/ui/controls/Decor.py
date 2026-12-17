"""The background of the full screen views: the charcoal fill and the decorated frame."""

from __future__ import annotations

from collections.abc import Iterable

from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node
from pygame.surface import Surface


class Decor(Node):
    """
    The background shared by the full screen views (the charcoal fill, then the frame of the
    screen with its decorations in each corner), drawn under its children: put it at the top of
    the tree, the content in it.
    """

    def __init__(self, theme: Theme, *, children: Iterable[Node] = ()) -> None:
        """
        Create the background.

        Args:
            theme (Theme): The colors of the background and of the frame.
            children (Iterable[Node]): The content of the screen, drawn over the background.
        """
        self.theme = theme
        super().__init__(children=children)

    def draw(self, surface: Surface) -> None:
        surface.fill(self.theme.CHARBON, self.rect)
        PixelFrame(self.rect, self.theme).draw(surface)
