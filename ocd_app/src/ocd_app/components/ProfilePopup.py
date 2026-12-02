"""The profile popup of the home screen: a pseudo input and an invite button."""

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.components.TextLayout import wrap_text
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.PartyStatus import PartyStatus
from ocd_app.services.Themes import Color, Theme
from ocd_app.view_models.ProfilePopupViewModel import (
    InviteMessages,
    ProfilePopupViewModel,
)
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class ProfilePopup:
    """
    A popup drawn over the home screen. It does not draw on the display itself:
    handle_event returns the regions that changed, and the view redraws them.
    """

    WIDTH: int = 400
    HEIGHT: int = 230
    PARTY_EXTRA_HEIGHT: int = 24
    LEAVE_TIMEOUT_MS: int = 5000

    def __init__(self, center: tuple[int, int], theme: Theme, view_model: ProfilePopupViewModel) -> None:
        self.theme = theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = view_model
        self.closed = False
        self._leave_message: str | None = None
        self._elapsed_ms = 0
        self._last_dots = 0
        self.rect = Rect(
            0,
            0,
            self.WIDTH,
            self.HEIGHT + (self.PARTY_EXTRA_HEIGHT if view_model.session.partner else 0),
        )
        self.rect.center = center

        grid = theme.GRID
        inner = self.rect.inflate(-4 * grid, -4 * grid)
        self._title_pos = inner.topleft
        self._is_in_party = bool(view_model.session.partner)

        self.close_button = Button(
            Rect(inner.right - 4 * grid, inner.top, 4 * grid, 4 * grid),
            theme,
            "X",
            self._close,
        )
        self.search_rect = Rect(
            inner.left,
            inner.top + 6 * grid,
            inner.width,
            5 * grid + (self.PARTY_EXTRA_HEIGHT if self._is_in_party else 0),
        )
        self.invite_button = Button(
            Rect(inner.left, self.search_rect.bottom + 2 * grid, inner.width, theme.BUTTON_HEIGHT),
            theme,
            self.i18n.getValue("profile_invite_button"),
            self._invite,
            primary=True,
        )
        self.leave_button = Button(
            self.invite_button.rect.copy(),
            theme,
            self.i18n.getValue("profile_leave_group"),
            self._leave_party,
        )
        self._message_pos = (self.rect.centerx, self.invite_button.rect.bottom + 2 * grid)

        self.invite_message_str: dict[InviteMessages, str] = {
            InviteMessages.UNKNOW_ERROR: self.i18n.getValue("profile_internal_error"),
            InviteMessages.INVITE_DECLINED: self.i18n.getValue("profile_invite_declined"),
            InviteMessages.PLAYER_OFFLINE: self.i18n.getValue("profile_player_offline"),
            InviteMessages.INVITE_TIMEOUT: self.i18n.getValue("profile_invite_timeout"),
            InviteMessages.CANNOT_INVITE_SELF: self.i18n.getValue("profile_invite_self"),
            InviteMessages.PARTY_FULL: self.i18n.getValue("profile_party_full"),
            InviteMessages.ENTER_PSEUDO: self.i18n.getValue("profile_enter_pseudo"),
        }

    def _is_pending(self) -> bool:
        status = getattr(self.view_model.party_service, "invite_status", PartyStatus.IDLE)
        return status is PartyStatus.PENDING or status == "PENDING"

    def _is_leaving(self) -> bool:
        return getattr(self.view_model.party_service, "leave_status", "IDLE") == "PENDING"

    def _leave_error_message(self, error: str) -> str:
        """Explain when the connected server does not yet support leaving a party."""
        if "LEAVE_PARTY" in error and ("inconnu" in error.lower() or "unknown" in error.lower()):
            key = "profile_leave_server_update"
        else:
            key = {
                "CONNECTION_LOST": "profile_leave_connection_lost",
                "NOT_IN_PARTY": "profile_leave_not_in_party",
                "CANNOT_LEAVE_DURING_SETUP": "profile_leave_during_setup",
                "LEAVE_PARTY_NOT_CONFIRMED": "profile_leave_not_confirmed",
            }.get(error, "profile_leave_failed")
        return self.i18n.getValue(key)

    def handle_event(self, event: Event) -> list[Rect]:
        """Change the state from an event."""
        pending = self._is_pending() or self._is_leaving()
        self.invite_button.enabled = not pending
        self.leave_button.enabled = not pending
        action_button = self.leave_button if self._is_in_party else self.invite_button
        buttons = [self.close_button, *([action_button] if not pending else [])]

        if event.type == pygame.MOUSEMOTION:
            return [button.rect for button in buttons if button.update_hover(event.pos)]

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for button in buttons:
                if button.click(event.pos):
                    return [self.rect]
            return []

        if pending:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self._close()
            return []

        if not self._is_in_party and event.type == pygame.TEXTINPUT and self.view_model.type_text(event.text):
            return [self.rect]

        if not self._is_in_party and event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE and self.view_model.erase():
                return [self.rect]
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._invite()
                return [self.rect]
            if event.key == pygame.K_ESCAPE:
                self._close()

        return []

    def _invite(self) -> None:
        """Send the invite and keep the popup open in PENDING state until a reply arrives."""
        if self._is_pending():
            return
        self._elapsed_ms = 0
        self._last_dots = 0
        self._leave_message = None
        self.view_model.invite()
        # La popup reste ouverte tant que invite_status == "PENDING"
        self.closed = False

    def _leave_party(self) -> None:
        """Ask the server to split both players into separate solo parties."""
        if self._is_leaving():
            return
        if not self.view_model.party_service.leave_party():
            error = getattr(self.view_model.party_service, "last_error_message", "")
            if not error:
                error = getattr(self.view_model.party_service, "last_error", "")
            self._leave_message = self._leave_error_message(str(getattr(error, "name", error)))
            self.view_model.party_service.leave_status = "IDLE"
            self.view_model.message = InviteMessages.NONE
            return
        self._elapsed_ms = 0
        self._leave_message = None
        self.view_model.message = InviteMessages.NONE
        self.closed = False

    def _close(self) -> None:
        """Ask the view to close the popup."""
        if self._is_leaving():
            return
        if self._is_pending():
            self.view_model.party_service.invite_status = PartyStatus.IDLE
        self.closed = True

    def draw(self, surface: Surface) -> None:
        """Draw the popup from its state."""
        theme = self.theme
        pending = self._is_pending() or self._is_leaving()
        self.invite_button.enabled = not pending
        self.leave_button.enabled = not pending

        PixelFrame(self.rect, theme, theme.FER_NOIR, theme.CUIVRE_CLAIR).draw(surface)
        title_key = "profile_group_title" if self._is_in_party else "profile_title"
        title = self._render(self.i18n.getValue(title_key), theme.GRID * 3, theme.CUIVRE_TEXTE)
        surface.blit(title, self._title_pos)

        if self._is_in_party:
            self._draw_wrapped_text(
                surface,
                self.i18n.getValue("profile_with_partner").format(partner=self.view_model.session.partner),
                self.search_rect,
                theme.GRID * 2,
                theme.OS_CLAIR,
            )
        else:
            PixelFrame(self.search_rect, theme, theme.CHARBON, theme.CUIVRE, decorative_corners=False).draw(surface)
            cursor = "" if pending else "_"
            query = self._render(self.view_model.query + cursor, theme.GRID * 2, theme.OS_CLAIR)
            self._draw_scrolling_text(surface, query, self.search_rect)

        # Boutons
        self.close_button.draw(surface)
        if not pending:
            (self.leave_button if self._is_in_party else self.invite_button).draw(surface)

        # Statut d'attente animé ou message d'erreur
        if pending:
            if self._is_leaving():
                message = self.i18n.getValue("profile_leaving_group")
            else:
                message = self.i18n.getValue("profile_waiting_response") + "." * self._last_dots
            wait_surface = self._render(message, theme.GRID * 2, theme.CUIVRE_TEXTE)
            surface.blit(wait_surface, wait_surface.get_rect(midtop=self._message_pos))
        elif self._leave_message is not None:
            msg_surface = self._render(self._leave_message, theme.GRID * 2, theme.ROUGE_HORREUR_CLAIR)
            surface.blit(msg_surface, msg_surface.get_rect(midtop=self._message_pos))
        elif self.view_model.message is not InviteMessages.NONE:
            msg_surface = self._render(self.invite_message_str[self.view_model.message] , theme.GRID * 2, theme.ROUGE_HORREUR_CLAIR)
            surface.blit(msg_surface, msg_surface.get_rect(midtop=self._message_pos))

    def _render(self, text: str, size: int, color: Color) -> Surface:
        """Render a text with the pixel font of the theme."""
        return self.theme.get_font(size).render(text, False, color)

    def _draw_wrapped_text(self, surface: Surface, text: str, area: Rect, size: int, color: Color) -> None:
        font = self.theme.get_font(size)
        lines = wrap_text(text, font, area.width - 2 * self.theme.GRID)
        line_height = font.get_linesize()
        top = area.centery - len(lines) * line_height // 2
        for index, line in enumerate(lines):
            rendered = font.render(line, False, color)
            surface.blit(rendered, rendered.get_rect(midtop=(area.centerx, top + index * line_height)))

    def _draw_scrolling_text(self, surface: Surface, rendered: Surface, area: Rect) -> None:
        padding = self.theme.GRID
        clip = area.inflate(-2 * padding, 0)
        previous_clip = surface.get_clip()
        surface.set_clip(clip)
        left = clip.left + min(0, clip.width - rendered.get_width())
        surface.blit(rendered, (left, area.centery - rendered.get_height() // 2))
        surface.set_clip(previous_clip)

    def update(self, dt_ms: int = 16) -> list[Rect]:
        """Vérifie en arrière-plan si l'invitation a été acceptée ou refusée."""
        # TODO : mettre ça en observable !
        service = self.view_model.party_service
        leave_status = getattr(service, "leave_status", "IDLE")
        if leave_status == "DONE":
            service.leave_status = "IDLE"
            self.view_model.session.partner = None
            self._leave_message = None
            self.closed = True
            return [self.rect]
        if leave_status == "ERROR":
            service.leave_status = "IDLE"
            error = getattr(service, "last_error_message", "") or getattr(service, "last_error", "")
            self._leave_message = self._leave_error_message(str(getattr(error, "name", error)))
            self.view_model.message = InviteMessages.NONE
            return [self.rect]
        if leave_status == "PENDING":
            self._elapsed_ms += dt_ms
            if self._elapsed_ms >= self.LEAVE_TIMEOUT_MS:
                service.leave_status = "ERROR"
                service.last_error_message = "CONNECTION_LOST"
                return [self.rect]
            return []

        status = getattr(service, "invite_status", PartyStatus.IDLE)
        if status is PartyStatus.ACCEPTED or status == "ACCEPTED":
            service.invite_status = PartyStatus.IDLE
            self.view_model.session.partner = self.view_model.query.strip()
            self._leave_message = None
            self.closed = True
            return [self.rect]

        if status is PartyStatus.ERROR or status == "ERROR":
            service.invite_status = PartyStatus.IDLE
            self.view_model.message = self.view_model.get_error()
            return [self.rect]

        if status is PartyStatus.PENDING or status == "PENDING":
            self._elapsed_ms += dt_ms
            dots = (self._elapsed_ms // 300) % 4
            if dots != self._last_dots:
                self._last_dots = dots
                return [self.rect]

        return []