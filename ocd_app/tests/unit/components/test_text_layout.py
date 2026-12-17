import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
from ocd_app.components.TextLayout import fit_text_font, wrap_text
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


def test_wrap_text_cuts_at_spaces_without_losing_a_character() -> None:
    pygame.init()
    try:
        font = Theme().get_font(16)
        text = "the quick brown fox jumps over the lazy dog"
        max_width = font.size("the quick ")[0] + 4

        lines = wrap_text(text, font, max_width)

        assert len(lines) > 1
        assert "".join(lines) == text
        assert all(line.endswith(" ") for line in lines[:-1])
        assert all(font.size(line.rstrip())[0] <= max_width for line in lines)
    finally:
        pygame.quit()


def test_wrap_text_cuts_a_word_longer_than_the_width_between_characters() -> None:
    pygame.init()
    try:
        font = Theme().get_font(16)
        text = "short " + "w" * 40 + " end"
        max_width = 100

        lines = wrap_text(text, font, max_width)

        assert "".join(lines) == text
        assert lines[0] == "short "
        assert all(font.size(line.rstrip())[0] <= max_width for line in lines)
    finally:
        pygame.quit()


def test_wrap_text_keeps_a_text_that_fits_on_one_line() -> None:
    pygame.init()
    try:
        font = Theme().get_font(16)

        assert wrap_text("hello world", font, 1000) == ("hello world",)
        assert wrap_text("", font, 1000) == ()
    finally:
        pygame.quit()
