import pygame
from ocd_app.services.Themes import Theme


def test_font_is_usable_after_pygame_restart() -> None:
    pygame.init()
    Theme().get_font(18)
    pygame.quit()
    pygame.init()
    theme: Theme = Theme()
    assert theme.get_font(18).render("ok", False, theme.OS_CLAIR).get_width() > 0
    pygame.quit()
