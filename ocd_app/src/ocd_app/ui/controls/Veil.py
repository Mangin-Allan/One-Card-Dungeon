"""A translucent layer that darkens what is under it (under a popup)."""

from __future__ import annotations

import pygame
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node, Prop
from pygame.surface import Surface


class Veil(Node):
    """
    A dark translucent layer over its rectangle, under a popup opened on a screen that stays alive
    (the screen under it is drawn again each time, so the veil never piles up).

    It is not interactive: ``PopupHost(view, veil=True)`` puts it under the popup, on the ``Modal``
    layer that keeps the screen from reacting.

    Attributes:
        ALPHA (int): How dark the veil is by default (0 to 255).
    """

    ALPHA: int = 200

    def __init__(self, theme: Theme, *, alpha: int = ALPHA, visible: Prop[bool] = True) -> None:
        """
        Create the veil.

        Args:
            theme (Theme): Gives the color of the veil.
            alpha (int): How dark the veil is (0 to 255).
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        self.theme = theme
        self.alpha = alpha
        self._surface = Surface((0, 0), pygame.SRCALPHA)
        super().__init__(visible=visible)

    def on_arranged(self) -> None:
        if self._surface.get_size() != self.rect.size:
            self._surface = Surface(self.rect.size, pygame.SRCALPHA)
            self._surface.fill((*self.theme.CHARBON, self.alpha))

    def draw(self, surface: Surface) -> None:
        surface.blit(self._surface, self.rect)
