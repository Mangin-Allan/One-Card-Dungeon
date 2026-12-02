import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest
from ocd_app.components.ProfilePopup import ProfilePopup
from ocd_app.services.Session import Session
from ocd_app.services.Themes import Theme
from ocd_app.view_models.ProfilePopupViewModel import ProfilePopupViewModel


@pytest.fixture(autouse=True)
def translations(i18n_service: object) -> None:
    """Provide in-memory labels without loading translation assets."""


class FakePartyService:
    invite_status = "IDLE"
    leave_status = "IDLE"
    last_error = ""

    def leave_party(self) -> bool:
        self.leave_status = "PENDING"
        return True


def test_leaving_a_group_waits_for_the_solo_party_update() -> None:
    pygame.init()
    try:
        service = FakePartyService()
        session = Session(player="Alice", partner="Bob")
        popup = ProfilePopup(
            (320, 240),
            Theme(),
            ProfilePopupViewModel(service, session),
        )

        dirty = popup.handle_event(
            pygame.event.Event(
                pygame.MOUSEBUTTONDOWN,
                button=1,
                pos=popup.leave_button.rect.center,
            )
        )

        assert dirty == [popup.rect]
        assert service.leave_status == "PENDING"
        assert not popup.closed

        service.leave_status = "DONE"
        assert popup.update() == [popup.rect]
        assert popup.closed
        assert session.partner is None
    finally:
        pygame.quit()


def test_unsupported_server_error_explains_that_the_server_needs_an_update() -> None:
    pygame.init()
    try:
        popup = ProfilePopup(
            (320, 240),
            Theme(),
            ProfilePopupViewModel(FakePartyService(), Session(player="Alice")),
        )

        assert popup._leave_error_message("Type de message lobby inconnu : 'LEAVE_PARTY'") == (
            "MULTIPLAYER SERVER NEEDS UPDATE"
        )
    finally:
        pygame.quit()


def test_long_partner_name_fits_in_a_taller_profile_popup() -> None:
    pygame.init()
    try:
        screen = pygame.Surface((800, 600))
        popup = ProfilePopup(
            (400, 300),
            Theme(),
            ProfilePopupViewModel(FakePartyService(), Session(player="Alice", partner="b" * 32)),
        )

        popup.draw(screen)

        assert popup.rect.height == popup.HEIGHT + popup.PARTY_EXTRA_HEIGHT
        assert popup.search_rect.height > 5 * popup.theme.GRID
        assert popup.rect.contains(popup.leave_button.rect)
    finally:
        pygame.quit()
