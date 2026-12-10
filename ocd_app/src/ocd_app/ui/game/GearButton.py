"""The gear of the game screen, which opens the pause menu."""

from __future__ import annotations

import math
from collections.abc import Callable

import pygame
from ocd_app.services.Themes import Theme
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.Node import Prop
from pygame.surface import Surface


class GearButton(ButtonNode):
    """
    A square button drawn as a gear instead of a text: copper, light on hover, grey while the game
    can't be paused (only between two turns).

    Attributes:
        TEETH (int): The number of teeth of the gear.
    """

    TEETH = 8

    def __init__(
        self,
        theme: Theme,
        on_click: Callable[[], object],
        *,
        size: int,
        enabled: Prop[bool] = True,
        visible: Prop[bool] = True,
    ) -> None:
        """
        Create the gear.

        Args:
            theme (Theme): The colors of the gear.
            on_click (Callable[[], object]): Called when the enabled gear is clicked.
            size (int): The side of the button.
            enabled (Prop[bool]): Whether it reacts to clicks, fixed or followed from the view model.
            visible (Prop[bool]): Whether it is shown, fixed or followed from the view model.
        """
        self.theme = theme
        super().__init__(theme, "", on_click, enabled=enabled, width=size, height=size, visible=visible)

    def draw(self, surface: Surface) -> None:
        theme, rect = self.theme, self.rect
        if not self.enabled:
            background, gear = theme.FER_NOIR, theme.GRIS_BORD
        elif self.hovered:
            background, gear = theme.CUIVRE, theme.OS_CLAIR
        else:
            background, gear = theme.FER_NOIR, theme.CUIVRE_CLAIR
        pygame.draw.rect(surface, background, rect)
        pygame.draw.rect(surface, theme.GRIS_BORD, rect, width=2)

        center = pygame.Vector2(rect.center)
        outer = rect.width * 0.36
        body = rect.width * 0.26
        hole = rect.width * 0.11
        tooth = max(2, round(rect.width * 0.14))
        for index in range(self.TEETH):
            angle = 2 * math.pi * index / self.TEETH
            tip = center + pygame.Vector2(math.cos(angle), math.sin(angle)) * outer
            pygame.draw.line(surface, gear, center, tip, tooth)
        pygame.draw.circle(surface, gear, center, body)
        pygame.draw.circle(surface, background, center, hole)
