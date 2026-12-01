import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
from ocd_app.components.TextLayout import fit_text_font
from ocd_app.services.Themes import Theme


def test_long_pseudo_font_fits_the_available_single_line_width() -> None:
    pygame.init()
    try:
        theme = Theme()
        pseudo = "p" * 32
        max_width = 184

        font = fit_text_font(pseudo, theme.get_font, max_width, 16, theme.GRID)

        assert font.size(pseudo)[0] <= max_width
    finally:
        pygame.quit()
