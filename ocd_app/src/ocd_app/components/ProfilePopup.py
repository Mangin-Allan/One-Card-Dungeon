"""The profile popup of the home screen: a pseudo input and an invite button."""

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.services.Themes import Color, Theme
from ocd_app.view_models.ProfilePopupViewModel import (
    INVITE_MESSAGES,
    ProfilePopupViewModel,
)
from pygame import Rect, Surface
from pygame.event import Event


class ProfilePopup:
    """
    A popup drawn over the home screen. It does not draw on the display itself:
    handle_event returns the regions that changed, and the view redraws them.
    """

    WIDTH: int = 400
    HEIGHT: int = 230

    def __init__(self, center: tuple[int, int], theme: Theme, view_model: ProfilePopupViewModel) -> None:
        self.theme = theme
        self.view_model = view_model
        self.closed = False
        self._elapsed_ms = 0
        self._last_dots = 0
        self.rect = Rect(0, 0, self.WIDTH, self.HEIGHT)
        self.rect.center = center

        grid = theme.GRID
        inner = self.rect.inflate(-4 * grid, -4 * grid)
        self._title_pos = inner.topleft

        self.close_button = Button(
            Rect(inner.right - 4 * grid, inner.top, 4 * grid, 4 * grid),
            theme,
            "X",
            self._close,
        )
        self.search_rect = Rect(inner.left, inner.top + 6 * grid, inner.width, 5 * grid)
        self.invite_button = Button(
            Rect(inner.left, self.search_rect.bottom + 2 * grid, inner.width, theme.BUTTON_HEIGHT),
            theme,
            "INVITE",
            self._invite,
            primary=True,
        )
        self._message_pos = (self.rect.centerx, self.invite_button.rect.bottom + 2 * grid)

    def _is_pending(self) -> bool:
        return getattr(self.view_model.party_service, "invite_status", "IDLE") == "PENDING"

    def handle_event(self, event: Event) -> list[Rect]:
        """Change the state from an event."""
        pending = self._is_pending()
        self.invite_button.enabled = not pending
        buttons = [self.close_button, *( [self.invite_button] if not pending else [] )]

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

        if event.type == pygame.TEXTINPUT and self.view_model.type_text(event.text):
            return [self.rect]

        if event.type == pygame.KEYDOWN:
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
        self.view_model.invite()
        # La popup reste ouverte tant que invite_status == "PENDING"
        self.closed = False

    def _close(self) -> None:
        """Ask the view to close the popup."""
        if self._is_pending():
            self.view_model.party_service.invite_status = "IDLE"
        self.closed = True

    def draw(self, surface: Surface) -> None:
        """Draw the popup from its state."""
        theme = self.theme
        pending = self._is_pending()
        self.invite_button.enabled = not pending

        PixelFrame(self.rect, theme, theme.FER_NOIR, theme.CUIVRE_CLAIR).draw(surface)
        surface.blit(self._render("INVITE A PLAYER", theme.GRID * 3, theme.CUIVRE_TEXTE), self._title_pos)

        # Champ de saisie du pseudo exact
        PixelFrame(self.search_rect, theme, theme.CHARBON, theme.CUIVRE, decorative_corners=False).draw(surface)
        cursor = "" if pending else "_"
        query = self._render(self.view_model.query + cursor, theme.GRID * 2, theme.OS_CLAIR)
        surface.blit(query, query.get_rect(midleft=(self.search_rect.left + theme.GRID, self.search_rect.centery)))

        # Boutons
        self.close_button.draw(surface)
        if not pending:
            self.invite_button.draw(surface)

        # Statut d'attente animé ou message d'erreur
        if pending:
            dots = "." * self._last_dots
            wait_surface = self._render(f"WAITING FOR RESPONSE{dots}", theme.GRID * 2, theme.CUIVRE_TEXTE)
            surface.blit(wait_surface, wait_surface.get_rect(midtop=self._message_pos))
        elif self.view_model.message:
            msg_surface = self._render(self.view_model.message, theme.GRID * 2, theme.ROUGE_HORREUR_CLAIR)
            surface.blit(msg_surface, msg_surface.get_rect(midtop=self._message_pos))

    def _render(self, text: str, size: int, color: Color) -> Surface:
        """Render a text with the pixel font of the theme."""
        return self.theme.get_font(size).render(text, False, color)

    def update(self, dt_ms: int = 16) -> list[Rect]:
        """Vérifie en arrière-plan si l'invitation a été acceptée ou refusée."""
        service = self.view_model.party_service
        status = getattr(service, "invite_status", "IDLE")

        if status == "ACCEPTED":
            service.invite_status = "IDLE"
            self.view_model.session.partner = self.view_model.query.strip()
            self.closed = True
            return [self.rect]

        if status == "ERROR":
            service.invite_status = "IDLE"
            error_code = getattr(service, "last_error", "PLAYER_OFFLINE")
            self.view_model.message = INVITE_MESSAGES.get(error_code, "PLAYER IS OFFLINE")
            return [self.rect]

        if status == "PENDING":
            self._elapsed_ms += dt_ms
            dots = (self._elapsed_ms // 300) % 4
            if dots != self._last_dots:
                self._last_dots = dots
                return [self.rect]

        return []