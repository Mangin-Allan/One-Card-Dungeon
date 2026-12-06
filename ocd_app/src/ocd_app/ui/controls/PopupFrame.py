"""The frame of a popup: a dark panel with a shadow, a border and a copper line on top."""

from __future__ import annotations

from collections.abc import Iterable

import pygame
from pygame.rect import Rect
from pygame.surface import Surface

from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node


class PopupFrame(Node):
    """
    The frame of a popup, drawn under its children.

    It is interactive: the clicks on the panel do not reach what is under the popup.

    Attributes:
        SHADOW_OFFSET (int): How far below the panel its shadow goes, in pixels.
    """

    SHADOW_OFFSET = 4
    interactive = True

    def __init__(
        self,
        theme: Theme,
        *,
        children: Iterable[Node] = (),
        width: int | None = None,
        height: int | None = None,
    ) -> None:
        self.theme = theme
        super().__init__(children=children, width=width, height=height)

    def bounds(self) -> Rect:
        """The panel and its shadow."""
        return self.rect.union(self.rect.move(0, self.SHADOW_OFFSET))

    def draw(self, surface: Surface) -> None:
        rect = self.rect
        pygame.draw.rect(surface, (0, 0, 0), rect.move(0, self.SHADOW_OFFSET))
        pygame.draw.rect(surface, self.theme.FER_NOIR, rect)
        pygame.draw.rect(surface, self.theme.GRIS_BORD, rect, 2)
        pygame.draw.rect(surface, self.theme.CUIVRE, (rect.left + 32, rect.top, rect.width - 64, 2))
