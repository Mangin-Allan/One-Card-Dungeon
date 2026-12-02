"""Reusable pixel-art frame component."""

import pygame
from ocd_app.services.Themes import Theme
from pygame.rect import Rect
from pygame.surface import Surface


class PixelFrame:
    """
    Draw a panel with the game's double border and copper corner brackets.

    Attributes:
        rect (Rect): Where the panel is drawn.
        theme (Theme): The graphic charter used for the colors.
        fill (Color): The background color (FER_NOIR by default).
        border (Color): The color of the inner border (GRIS_BORD by default).
        decorative_corners (bool): Whether the copper brackets, squares and teal lines are drawn.

    Methods:
        draw(self, surface: Surface) -> None:
            Render the frame on a surface.
    """

    def __init__(
        self,
        rect: Rect,
        theme: Theme,
        fill: tuple[int, int, int] | None = None,
        border: tuple[int, int, int] | None = None,
        decorative_corners: bool = True,
    ) -> None:
        """
        Create a frame (nothing is drawn before draw).

        Args:
            rect (Rect): Where the panel is drawn.
            theme (Theme): The graphic charter used for the colors.
            fill (tuple[int, int, int] | None): The background color, FER_NOIR if not given.
            border (tuple[int, int, int] | None): The color of the inner border, GRIS_BORD if not given.
            decorative_corners (bool): Whether the corner decorations are drawn (False for a button).
        """
        self.rect = rect
        self.theme = theme
        self.fill = theme.FER_NOIR if fill is None else fill
        self.border = theme.GRIS_BORD if border is None else border
        self.decorative_corners = decorative_corners

    def draw(self, surface: Surface) -> None:
        """
        Render the frame and its decorative corner details.

        Args:
            surface (Surface): The surface on which the frame is drawn.
        """
        pygame.draw.rect(surface, self.fill, self.rect)
        frame_border = self.theme.GRIS_BORD if self.decorative_corners else self.border
        pygame.draw.rect(surface, frame_border, self.rect, 3)
        pygame.draw.rect(surface, self.border, self.rect.inflate(-8, -8), 1)
        if not self.decorative_corners:
            return

        corner_size = min(18, self.rect.width // 6, self.rect.height // 3)
        left, top = self.rect.left, self.rect.top
        right, bottom = self.rect.right - 1, self.rect.bottom - 1
        corners = (
            ((left + 5, top + corner_size), (left + 5, top + 5), (left + corner_size, top + 5)),
            ((right - corner_size, top + 5), (right - 5, top + 5), (right - 5, top + corner_size)),
            ((left + 5, bottom - corner_size), (left + 5, bottom - 5), (left + corner_size, bottom - 5)),
            ((right - corner_size, bottom - 5), (right - 5, bottom - 5), (right - 5, bottom - corner_size)),
        )
        for first, middle, last in corners:
            pygame.draw.line(surface, self.theme.CUIVRE_CLAIR, first, middle, 3)
            pygame.draw.line(surface, self.theme.CUIVRE_CLAIR, middle, last, 3)

        square_size = 4
        squares = (
            Rect(left + 10, top + 10, square_size, square_size),
            Rect(right - 13, top + 10, square_size, square_size),
            Rect(left + 10, bottom - 13, square_size, square_size),
            Rect(right - 13, bottom - 13, square_size, square_size),
        )
        for square in squares:
            pygame.draw.rect(surface, self.theme.CUIVRE_CLAIR, square)

        teal_segments = (
            ((right - 42, top + 5), (right - 24, top + 5)),
            ((left + 24, bottom - 5), (left + 42, bottom - 5)),
        )
        for start, end in teal_segments:
            pygame.draw.line(surface, self.theme.VERT_DE_GRIS, start, end, 3)
