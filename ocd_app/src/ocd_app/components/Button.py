"""A clickable rectangular button."""

from collections.abc import Callable

import pygame
from ocd_app.components.TextLayout import fit_text_font
from ocd_app.services.Themes import Theme
from pygame.rect import Rect
from pygame.surface import Surface


class Button:
    """
    A clickable rectangular button, drawn with the colors of the theme.

    Attributes:
        rect (Rect): Position and size of the button.
        theme (Theme): The graphic charter used to draw it.
        label (str): The text displayed in the button.
        on_click (Callable[[], None]): The function called when the button is clicked.
        primary (bool): Whether the button uses the accent color (main action of a screen).
        enabled (bool): Whether the button reacts to clicks. A disabled button is greyed out.
        selected (bool): Whether the button is highlighted as the current choice (even when disabled).
        hovered (bool): Whether the mouse is over the button. Set by update_hover, read by draw:
            draw never reads the mouse itself, so the view knows when to redraw the button.

    Methods:
        contains(self, position: tuple[int, int]) -> bool:
            Tell whether a position is inside the button.
        click(self, position: tuple[int, int]) -> bool:
            Call on_click if the position hits the enabled button.
        update_hover(self, position: tuple[int, int]) -> bool:
            Update hovered from the mouse position, tell whether it changed.
        draw(self, surface: Surface) -> None:
            Render the button on a surface.
    """

    def __init__(
        self,
        rect: Rect,
        theme: Theme,
        label: str,
        on_click: Callable[[], None],
        *,
        primary: bool = False,
    ) -> None:
        """
        Create a button.

        Args:
            rect (Rect): Position and size of the button.
            theme (Theme): The graphic charter used to draw the button.
            label (str): The text displayed in the button.
            on_click (Callable[[], None]): The function called when the button is clicked.
            primary (bool): Whether the button uses the accent color.
        """
        self.rect = rect
        self.theme = theme
        self.label = label
        self.on_click = on_click
        self.primary = primary
        self.enabled = True
        self.selected = False
        self.hovered = False

    def contains(self, position: tuple[int, int]) -> bool:
        """
        Tell whether a position is inside the button.

        Args:
            position (tuple[int, int]): The (x, y) position, in screen pixels.

        Returns:
            bool: True if the position is inside the button.
        """
        return self.rect.collidepoint(position)

    def click(self, position: tuple[int, int]) -> bool:
        """
        Call on_click if the position hits the button and the button is enabled.

        Args:
            position (tuple[int, int]): The (x, y) position of the click.

        Returns:
            bool: True if the click has been consumed by this button.
        """
        if not self.enabled or not self.contains(position):
            return False
        self.on_click()
        return True

    def update_hover(self, position: tuple[int, int]) -> bool:
        """
        Update hovered from the mouse position.

        Args:
            position (tuple[int, int]): The (x, y) position of the mouse.

        Returns:
            bool: True if hovered changed, i.e. if the button has to be redrawn.
        """
        hovered = self.contains(position)
        if hovered == self.hovered:
            return False
        self.hovered = hovered
        return True

    def draw(self, surface: Surface) -> None:
        """
        Render the button: its color depends on its state (selected, disabled, primary, hovered).

        Args:
            surface (Surface): The surface on which the button is drawn.
        """
        if self.selected or (self.enabled and self.primary):  # a disabled button still shows the current choice
            background, text_color = self.theme.CUIVRE_CLAIR, self.theme.CHARBON
        elif not self.enabled:
            background, text_color = self.theme.FER_NOIR, self.theme.GRIS_BORD
        elif self.hovered:
            background, text_color = self.theme.CUIVRE, self.theme.OS_CLAIR
        else:
            background, text_color = self.theme.FER_NOIR, self.theme.OS_CLAIR

        pygame.draw.rect(surface, background, self.rect)
        pygame.draw.rect(surface, self.theme.GRIS_BORD, self.rect, width=2)
        # Un libellé trop long (une traduction) prend une police plus petite plutôt que de déborder
        font = fit_text_font(
            self.label,
            self.theme.get_font,
            self.rect.width - 2 * self.theme.GRID,
            self.theme.GRID * 2,
            self.theme.GRID,
        )
        text = font.render(self.label, False, text_color)
        surface.blit(text, text.get_rect(center=self.rect.center))
