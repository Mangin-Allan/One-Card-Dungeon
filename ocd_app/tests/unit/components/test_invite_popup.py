import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest
from ocd_app.components.InvitePopup import InvitePopup
from ocd_app.components.TextLayout import wrap_text
from ocd_app.services.Themes import Theme


@pytest.fixture(autouse=True)
def translations(i18n_service: object) -> None:
    """Provide in-memory labels without loading translation assets."""


def test_long_sender_name_wraps_inside_group_request_popup() -> None:
    pygame.init()
    try:
        screen = pygame.Surface((800, 600))
        theme = Theme()
        popup = InvitePopup((400, 300), theme, {"invite_id": "id", "from": "a" * 32})
        font = theme.get_font(theme.GRID * 2)

        popup.draw(screen)
        lines = wrap_text(f"{popup.sender.upper()} INVITES YOU", font, popup.rect.width - 8 * theme.GRID)

        assert "".join(lines) == f"{popup.sender.upper()} INVITES YOU"
        assert all(font.size(line)[0] <= popup.rect.width - 8 * theme.GRID for line in lines)
        assert popup.rect.contains(popup.accept_button.rect)
        assert popup.rect.contains(popup.decline_button.rect)
    finally:
        pygame.quit()
