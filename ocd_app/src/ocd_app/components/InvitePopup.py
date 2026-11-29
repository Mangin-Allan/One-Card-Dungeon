import pygame
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.components.TextLayout import wrap_text
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Color, Theme
from ocd_app.shared.IPartyService import IPartyService


class InvitePopup:
    """Popup affichée chez le joueur invité lorsqu'une demande de groupe arrive."""

    WIDTH: int = 380
    HEIGHT: int = 220

    def __init__(self, center: tuple[int, int], theme: Theme, invite_data: dict[str, str]) -> None:
        self.theme = theme
        self.i18n = InternationalisationService.getInstance()
        self.invite_id: str = invite_data["invite_id"]
        self.sender: str = invite_data["from"]
        self.closed = False
        self.accepted = False

        self.rect = Rect(0, 0, self.WIDTH, self.HEIGHT)
        self.rect.center = center
        grid = theme.GRID
        inner = self.rect.inflate(-4 * grid, -4 * grid)

        btn_width = (inner.width - 2 * grid) // 2
        btn_y = inner.bottom - theme.BUTTON_HEIGHT

        self.accept_button = Button(
            Rect(inner.left, btn_y, btn_width, theme.BUTTON_HEIGHT),
            theme,
            self.i18n.getValue("invite_accept"),
            self._accept,
            primary=True,
        )
        self.decline_button = Button(
            Rect(inner.right - btn_width, btn_y, btn_width, theme.BUTTON_HEIGHT),
            theme,
            self.i18n.getValue("invite_decline"),
            self._decline,
        )

    def handle_event(self, event: Event) -> list[Rect]:
        buttons = [self.accept_button, self.decline_button]
        if event.type == pygame.MOUSEMOTION:
            return [b.rect for b in buttons if b.update_hover(event.pos)]
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for b in buttons:
                if b.click(event.pos):
                    return [self.rect]
        return []

    def _accept(self) -> None:
        service = IPartyService.instance()
        if hasattr(service, "accept_invite"):
            service.accept_invite(self.invite_id)
        self.closed = True
        self.accepted = True

    def _decline(self) -> None:
        service = IPartyService.instance()
        if hasattr(service, "decline_invite"):
            service.decline_invite(self.invite_id)
        self.closed = True

    def draw(self, surface: Surface) -> None:
        theme = self.theme
        PixelFrame(self.rect, theme, theme.FER_NOIR, theme.CUIVRE_CLAIR).draw(surface)
        title = self._render(self.i18n.getValue("invite_party_invite"), theme.GRID * 3, theme.CUIVRE_TEXTE)
        surface.blit(title, title.get_rect(midtop=(self.rect.centerx, self.rect.top + 2 * theme.GRID)))

        font = theme.get_font(theme.GRID * 2)
        invitation_message = f"{self.sender.upper()} {self.i18n.getValue('invite_invite_you')}"
        lines = wrap_text(
            invitation_message,
            font,
            self.rect.width - 8 * theme.GRID,
        )
        line_height = font.get_linesize()
        top = self.rect.centery - len(lines) * line_height // 2 - theme.GRID
        for index, line in enumerate(lines):
            msg = font.render(line, False, theme.OS_CLAIR)
            surface.blit(msg, msg.get_rect(midtop=(self.rect.centerx, top + index * line_height)))

        self.accept_button.draw(surface)
        self.decline_button.draw(surface)

    def _render(self, text: str, size: int, color: Color) -> Surface:
        return self.theme.get_font(size).render(text, True, color)