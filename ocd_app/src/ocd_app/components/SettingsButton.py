"""A square button drawn as a gear, which opens the settings."""

import math

import pygame
from ocd_app.components.Button import Button
from pygame.surface import Surface


class SettingsButton(Button):
    """
    A square button showing a gear instead of a text label.

    It is drawn with the theme's colors and greyed out when disabled, like a Button.

    Attributes:
        TEETH (int): The number of teeth of the gear.

    Methods:
        draw(self, surface: Surface) -> None:
            Render the gear on a surface.
    """

    TEETH = 8

    def draw(self, surface: Surface) -> None:
        """
        Render the button: a frame with a gear, colored by the state of the button.

        Args:
            surface (Surface): The surface on which the button is drawn.
        """
        if not self.enabled:
            background, gear = self.theme.FER_NOIR, self.theme.GRIS_BORD
        elif self.hovered:
            background, gear = self.theme.CUIVRE, self.theme.OS_CLAIR
        else:
            background, gear = self.theme.FER_NOIR, self.theme.CUIVRE_CLAIR

        pygame.draw.rect(surface, background, self.rect)
        pygame.draw.rect(surface, self.theme.GRIS_BORD, self.rect, width=2)

        center = pygame.Vector2(self.rect.center)
        outer = self.rect.width * 0.36
        body = self.rect.width * 0.26
        hole = self.rect.width * 0.11
        tooth = max(2, round(self.rect.width * 0.14))
        for index in range(self.TEETH):
            angle = 2 * math.pi * index / self.TEETH
            tip = center + pygame.Vector2(math.cos(angle), math.sin(angle)) * outer
            pygame.draw.line(surface, gear, center, tip, tooth)
        pygame.draw.circle(surface, gear, center, body)
        pygame.draw.circle(surface, background, center, hole)
