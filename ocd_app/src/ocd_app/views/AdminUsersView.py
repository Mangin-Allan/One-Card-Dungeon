"""Administrator screen for listing, deleting and resetting player accounts."""

import threading
from collections.abc import Callable

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.HttpAdminService import (
    AdminPlayer,
    AdminRequestError,
    HttpAdminService,
)
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.views.AbcView import AbcView
from ocd_app.views.HomeView import HomeView
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class AdminUsersView(AbcView):
    """Manage accounts through protected server routes."""

    MARGIN: int = 32
    ROW_HEIGHT: int = 42
    MAX_PASSWORD_LENGTH: int = 16

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.auth = IAuthService.instance()
        self.service = HttpAdminService(self.auth)
        width, height = screen.get_size()
        self.list_rect = Rect(
            self.MARGIN,
            126,
            width - 2 * self.MARGIN,
            max(self.ROW_HEIGHT * 3, height - 272),
        )
        self._visible_rows = max(1, (self.list_rect.height - 4) // self.ROW_HEIGHT)
        self._scroll = 0
        self._players: list[AdminPlayer] = []
        self._selected_id: int | None = None
        self._password = ""
        self._password_focused = False
        self._confirming_delete = False
        self._busy = False
        self._result: tuple[list[AdminPlayer] | None, int | None] | None = None
        self._success_message = "admin_loaded"
        self._clear_password = False
        self._status_key = "admin_loading"
        self._status_status: int | None = None
        self._back_button = Button(
            Rect(self.MARGIN, 32, 64, 56), self.theme, "<", self._back
        )
        self._input_rect = Rect(self.MARGIN, height - 100, min(180, width // 3), 52)
        action_x = self._input_rect.right + 12
        action_gap = 8
        action_width = (width - action_x - self.MARGIN - 2 * action_gap) // 3
        self._set_button = Button(
            Rect(action_x, height - 100, action_width, 52),
            self.theme,
            self.i18n.getValue("admin_set_password"),
            self._set_password,
        )
        self._role_button = Button(
            Rect(action_x + action_width + action_gap, height - 100, action_width, 52),
            self.theme,
            self.i18n.getValue("admin_promote"),
            self._toggle_admin_role,
        )
        self._delete_button = Button(
            Rect(
                action_x + 2 * (action_width + action_gap),
                height - 100,
                action_width,
                52,
            ),
            self.theme,
            self.i18n.getValue("admin_delete"),
            self._ask_delete,
        )
        self._confirm_button = Button(
            Rect(action_x, height - 100, action_width, 52),
            self.theme,
            self.i18n.getValue("admin_confirm"),
            self._delete_selected,
        )
        self._cancel_button = Button(
            Rect(action_x + action_width + 12, height - 100, action_width, 52),
            self.theme,
            self.i18n.getValue("admin_cancel"),
            self._cancel_delete,
        )
        self._title_font = self.theme.get_font(self.theme.GRID * 4)
        self._body_font = self.theme.get_font(self.theme.GRID * 2)
        self._small_font = self.theme.get_font(self.theme.GRID)
        super().__init__(screen, navigation_manager)
        self._start_request(self.service.list_players)

    def handle_event(self, event: Event) -> None:
        if event.type == pygame.MOUSEWHEEL and self.list_rect.collidepoint(pygame.mouse.get_pos()):
            self._scroll = max(
                0,
                min(
                    max(0, len(self._players) - self._visible_rows),
                    self._scroll - event.y,
                ),
            )
            self.refresh()
        elif event.type == pygame.MOUSEMOTION:
            changed = False
            for button in self._active_buttons():
                changed = button.update_hover(event.pos) or changed
            if changed:
                self.refresh()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._back_button.click(event.pos):
                return
            self._password_focused = self._input_rect.collidepoint(event.pos)
            if self._confirming_delete:
                for button in (self._confirm_button, self._cancel_button):
                    if button.click(event.pos):
                        return
            else:
                if (
                    self._set_button.click(event.pos)
                    or self._role_button.click(event.pos)
                    or self._delete_button.click(event.pos)
                ):
                    return
                if self.list_rect.collidepoint(event.pos):
                    row = int(
                        (event.pos[1] - self.list_rect.top) // self.ROW_HEIGHT
                        + self._scroll
                    )
                    if 0 <= row < len(self._players):
                        self._selected_id = self._players[row].id
                self.refresh()
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self._confirming_delete:
                    self._cancel_delete()
                else:
                    self._back()
            elif self._password_focused and not self._busy:
                if event.key == pygame.K_BACKSPACE:
                    self._password = self._password[:-1]
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self._set_password()
                elif event.unicode.isprintable() and len(self._password) < self.MAX_PASSWORD_LENGTH:
                    self._password += event.unicode
                self.refresh()

    def update(self, dt_ms: int) -> None:
        del dt_ms
        if self._result is None:
            return
        players, status = self._result
        self._result = None
        self._busy = False
        self._confirming_delete = False
        if status is not None:
            self._status_key = "admin_request_failed"
            self._status_status = status
        else:
            self._players = players or []
            if self._selected_id is not None and not any(
                player.id == self._selected_id for player in self._players
            ):
                self._selected_id = None
            self._status_key = self._success_message
            self._status_status = None
            if self._clear_password:
                self._password = ""
                self._clear_password = False
        self._scroll = min(self._scroll, max(0, len(self._players) - self._visible_rows))
        self.refresh()

    def draw(self) -> None:
        selected_player = next(
            (player for player in self._players if player.id == self._selected_id),
            None,
        )
        self._set_button.enabled = (
            selected_player is not None and bool(self._password) and not self._busy
        )
        self._delete_button.enabled = (
            selected_player is not None
            and selected_player.username != self.auth.session.player
            and not self._busy
        )
        admin_count = sum(player.is_admin for player in self._players)
        self._role_button.label = self.i18n.getValue(
            "admin_demote" if selected_player is not None and selected_player.is_admin else "admin_promote"
        )
        self._role_button.enabled = (
            selected_player is not None
            and selected_player.username != self.auth.session.player
            and not self._busy
            and (not selected_player.is_admin or admin_count > 1)
        )
        self._confirm_button.enabled = not self._busy
        self._cancel_button.enabled = not self._busy
        self.screen.fill(self.theme.CHARBON)
        PixelFrame(self.screen.get_rect(), self.theme).draw(self.screen)
        title = self._title_font.render(
            self.i18n.getValue("admin_title"), False, self.theme.OS_CLAIR
        )
        self.screen.blit(title, title.get_rect(center=(self.screen.get_width() // 2, 60)))
        self._back_button.draw(self.screen)

        PixelFrame(
            self.list_rect,
            self.theme,
            fill=self.theme.BOIS_SOMBRE,
            border=self.theme.CUIVRE,
            decorative_corners=False,
        ).draw(self.screen)
        clip = self.screen.get_clip()
        self.screen.set_clip(self.list_rect.inflate(-4, -4))
        for visible_index, player in enumerate(
            self._players[self._scroll : self._scroll + self._visible_rows]
        ):
            row = Rect(
                self.list_rect.left + 4,
                self.list_rect.top + 4 + visible_index * self.ROW_HEIGHT,
                self.list_rect.width - 8,
                self.ROW_HEIGHT,
            )
            if player.id == self._selected_id:
                pygame.draw.rect(self.screen, self.theme.FER_NOIR, row)
            label = player.username
            if player.is_admin:
                label += "  ·  " + self.i18n.getValue("admin_role")
            text = self._body_font.render(label, False, self.theme.OS_CLAIR)
            self.screen.blit(text, text.get_rect(midleft=(row.left + 12, row.centery)))
        self.screen.set_clip(clip)

        PixelFrame(
            self._input_rect,
            self.theme,
            fill=self.theme.BOIS_SOMBRE,
            border=self.theme.CUIVRE_CLAIR if self._password_focused else self.theme.CUIVRE,
            decorative_corners=False,
        ).draw(self.screen)
        password_text = "*" * len(self._password) or self.i18n.getValue("admin_password_hint")
        password_color = self.theme.OS_CLAIR if self._password else self.theme.GRIS_TEXTE
        rendered_password = self._body_font.render(password_text, False, password_color)
        self.screen.blit(
            rendered_password,
            rendered_password.get_rect(midleft=(self._input_rect.left + 12, self._input_rect.centery)),
        )
        if self._confirming_delete:
            self._confirm_button.draw(self.screen)
            self._cancel_button.draw(self.screen)
        else:
            self._set_button.draw(self.screen)
            self._role_button.draw(self.screen)
            self._delete_button.draw(self.screen)

        status = self.i18n.getValue(self._status_key)
        if self._status_status is not None:
            status = status.format(status=self._status_status)
        elif self._confirming_delete:
            status = self.i18n.getValue("admin_delete_warning")
        elif self._busy:
            status = self.i18n.getValue("admin_loading")
        status_surface = self._small_font.render(status, False, self.theme.CUIVRE_TEXTE)
        self.screen.blit(
            status_surface,
            status_surface.get_rect(midtop=(self.screen.get_width() // 2, self._input_rect.bottom + 12)),
        )

    def _active_buttons(self) -> tuple[Button, ...]:
        if self._confirming_delete:
            return self._back_button, self._confirm_button, self._cancel_button
        return (
            self._back_button,
            self._set_button,
            self._role_button,
            self._delete_button,
        )

    def _start_request(
        self,
        operation: Callable[[], list[AdminPlayer]],
        success_message: str = "admin_loaded",
        clear_password: bool = False,
    ) -> None:
        if self._busy:
            return
        self._busy = True
        self._status_key = "admin_loading"
        self._status_status = None
        self._success_message = success_message
        self._clear_password = clear_password

        def request() -> None:
            try:
                players = operation()
            except AdminRequestError as error:
                self._result = (None, error.status_code)
            else:
                self._result = (players, None)

        threading.Thread(target=request, daemon=True).start()
        self.refresh()

    def _set_password(self) -> None:
        player_id = self._selected_id
        if player_id is None or not self._password or self._busy or self._confirming_delete:
            return
        password = self._password

        def operation() -> list[AdminPlayer]:
            self.service.set_password(player_id, password)
            return self.service.list_players()

        self._start_request(operation, "admin_password_changed", clear_password=True)

    def _toggle_admin_role(self) -> None:
        selected_player = next(
            (player for player in self._players if player.id == self._selected_id),
            None,
        )
        if (
            selected_player is None
            or selected_player.username == self.auth.session.player
            or self._busy
        ):
            return
        new_role = not selected_player.is_admin
        player_id = selected_player.id

        def operation() -> list[AdminPlayer]:
            self.service.set_admin_role(player_id, new_role)
            return self.service.list_players()

        self._start_request(
            operation,
            "admin_promoted" if new_role else "admin_demoted",
        )

    def _ask_delete(self) -> None:
        if self._selected_id is None or self._busy:
            return
        self._confirming_delete = True
        self.refresh()

    def _delete_selected(self) -> None:
        player_id = self._selected_id
        if player_id is None or self._busy:
            return

        def operation() -> list[AdminPlayer]:
            self.service.delete_player(player_id)
            return self.service.list_players()

        self._start_request(operation, "admin_player_deleted")

    def _cancel_delete(self) -> None:
        self._confirming_delete = False
        self.refresh()

    def _back(self) -> None:
        self.navigation_manager.goto(HomeView)
