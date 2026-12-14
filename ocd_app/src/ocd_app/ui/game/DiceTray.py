"""The tray of the dice on the game screen, under the panel of the player."""

from __future__ import annotations

import pygame
from ocd_app.services.Themes import Theme
from ocd_app.ui.Node import Node, Prop
from ocd_app.view_models.DiceTrayViewModel import DICE_COUNT
from pygame.rect import Rect
from pygame.surface import Surface


class DiceTray(Node):
    """
    The tray of the dice: its title, and the place of each die before it is put in a slot. The
    dice themselves are drawn over it by DiceLayer. It is shown while the dice are rolled and assigned.

    Attributes:
        DIE_GAP (int): The space between two dice.
        DICE_TOP (int): Where the dice are, from the top of the tray (under the title).
        die_size (int): The size of a die.

    Methods:
        home(self, index: int) -> Rect:
            The place of a die in the tray.
    """

    DIE_GAP = 8
    DICE_TOP = 24

    def __init__(
        self,
        theme: Theme,
        title: str,
        *,
        die_size: int,
        height: int | None = None,
        visible: Prop[bool] = True,
    ) -> None:
        """
        Create the tray.

        Args:
            theme (Theme): The graphic charter.
            title (str): The text above the dice.
            die_size (int): The size of a die.
            height (int | None): The height asked to the parent.
            visible (Prop[bool]): Whether it is shown, followed from the view model.
        """
        super().__init__(height=height, visible=visible)
        self.theme = theme
        self.die_size = die_size
        self._title = theme.get_font(theme.GRID * 2).render(title, False, theme.GRIS_TEXTE)

    def home(self, index: int) -> Rect:
        """
        The place of a die in the tray: the dice are side by side, centered.

        Args:
            index (int): The index of the die.

        Returns:
            Rect: Where the die is drawn, in screen pixels.
        """
        size, gap = self.die_size, self.DIE_GAP
        width = DICE_COUNT * size + (DICE_COUNT - 1) * gap
        left = self.rect.centerx - width // 2 + index * (size + gap)
        return Rect(left, self.rect.top + self.DICE_TOP, size, size)

    def draw(self, surface: Surface) -> None:
        pygame.draw.rect(surface, self.theme.FER_NOIR, self.rect)
        surface.blit(self._title, self._title.get_rect(midtop=(self.rect.centerx, self.rect.top + 6)))
