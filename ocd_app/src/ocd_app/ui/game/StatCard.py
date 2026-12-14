"""A stat card of the game screen (move, attack, defense, range), in the panels of the monster and of the player."""

from __future__ import annotations

from collections.abc import Iterable

from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node
from pygame.surface import Surface


class StatCard(Node):
    """
    The frame of a stat card and the icon of its stat, which never change. What changes on the card
    (its values, the slot of a die) is given as children, each redrawn alone: place each one in the
    card with an ``Align`` (they all take the whole card).

    Attributes:
        theme (Theme): The graphic charter.
        icon (Surface): The icon of the stat.
        icon_top (int): Where the icon is, from the top of the card.
    """

    def __init__(
        self,
        theme: Theme,
        icon: Surface,
        *,
        icon_top: int,
        width: int,
        children: Iterable[Node] = (),
    ) -> None:
        """
        Create a card.

        Args:
            theme (Theme): The graphic charter.
            icon (Surface): The icon of the stat, centered at the top of the card.
            icon_top (int): Where the icon is, from the top of the card.
            width (int): The width asked to the parent.
            children (Iterable[Node]): What changes on the card.
        """
        self.theme = theme
        self.icon = icon
        self.icon_top = icon_top
        super().__init__(children=children, width=width)

    def draw(self, surface: Surface) -> None:
        theme, rect = self.theme, self.rect
        PixelFrame(rect, theme, fill=theme.CHARBON, border=theme.GRIS_BORD, decorative_corners=False).draw(surface)
        surface.blit(self.icon, self.icon.get_rect(midtop=(rect.centerx, rect.top + self.icon_top)))
