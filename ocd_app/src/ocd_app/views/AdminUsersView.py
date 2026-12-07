"""Administrator screen for listing, deleting and resetting player accounts."""

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.view_models.AdminUsersViewModel import AdminUsersViewModel
from ocd_app.views.AbcView import AbcView
from ocd_app.views.HomeView import HomeView
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface


class AdminUsersView(AbcView):
    """Manage accounts through protected server routes."""

    MARGIN: int = 32
    ROW_HEIGHT: int = 42
    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = AdminUsersViewModel(IAuthService.instance())
        width, height = screen.get_size()
        self.list_rect = Rect(
            self.MARGIN,
            126,
            width - 2 * self.MARGIN,
            max(self.ROW_HEIGHT * 3, height - 272),
        )
        self._visible_rows = max(1, (self.list_rect.height - 4) // self.ROW_HEIGHT)
        self._password_focused = False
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
    def handle_event(self, event: Event) -> None:
        # La position de la molette est celle de la souris sur le canevas (ResponsiveDisplay.map_event)
        if event.type == pygame.MOUSEWHEEL and self.list_rect.collidepoint(getattr(event, "pos", (-1, -1))):
            self.view_model.scroll_by(-event.y, self._visible_rows)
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
            if self.view_model.confirming_delete:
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
                        + self.view_model.scroll
                    )
                    self.view_model.select_row(row)
                self.refresh()
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.view_model.confirming_delete:
                    self._cancel_delete()
                else:
                    self._back()
            elif self._password_focused and not self.view_model.busy:
                if event.key == pygame.K_BACKSPACE:
                    self.view_model.erase_password()
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self._set_password()
                elif event.unicode.isprintable():
                    self.view_model.type_password(event.unicode)
                self.refresh()

    def update(self, dt_ms: int) -> None:
        del dt_ms
        if self.view_model.update(self._visible_rows):
            self.refresh()

    def draw(self) -> None:
        model = self.view_model
        self._set_button.enabled = model.can_set_password
        self._delete_button.enabled = model.can_delete
        self._role_button.label = self.i18n.getValue(model.role_button_key)
        self._role_button.enabled = model.can_toggle_admin_role
        self._confirm_button.enabled = not model.busy
        self._cancel_button.enabled = not model.busy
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
            model.players[model.scroll : model.scroll + self._visible_rows]
        ):
            row = Rect(
                self.list_rect.left + 4,
                self.list_rect.top + 4 + visible_index * self.ROW_HEIGHT,
                self.list_rect.width - 8,
                self.ROW_HEIGHT,
            )
            if player.id == model.selected_id:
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
        password_text = "*" * len(model.password) or self.i18n.getValue("admin_password_hint")
        password_color = self.theme.OS_CLAIR if model.password else self.theme.GRIS_TEXTE
        rendered_password = self._body_font.render(password_text, False, password_color)
        self.screen.blit(
            rendered_password,
            rendered_password.get_rect(midleft=(self._input_rect.left + 12, self._input_rect.centery)),
        )
        if model.confirming_delete:
            self._confirm_button.draw(self.screen)
            self._cancel_button.draw(self.screen)
        else:
            self._set_button.draw(self.screen)
            self._role_button.draw(self.screen)
            self._delete_button.draw(self.screen)

        status = self.i18n.getValue(model.status_key)
        if model.status_status is not None:
            status = status.format(status=model.status_status)
        elif model.confirming_delete:
            status = self.i18n.getValue("admin_delete_warning")
        elif model.busy:
            status = self.i18n.getValue("admin_loading")
        status_surface = self._small_font.render(status, False, self.theme.CUIVRE_TEXTE)
        self.screen.blit(
            status_surface,
            status_surface.get_rect(midtop=(self.screen.get_width() // 2, self._input_rect.bottom + 12)),
        )

    def _active_buttons(self) -> tuple[Button, ...]:
        if self.view_model.confirming_delete:
            return self._back_button, self._confirm_button, self._cancel_button
        return (
            self._back_button,
            self._set_button,
            self._role_button,
            self._delete_button,
        )

    def _set_password(self) -> None:
        if self.view_model.set_password():
            self.refresh()

    def _toggle_admin_role(self) -> None:
        if self.view_model.toggle_admin_role():
            self.refresh()

    def _ask_delete(self) -> None:
        if self.view_model.ask_delete():
            self.refresh()

    def _delete_selected(self) -> None:
        if self.view_model.delete_selected():
            self.refresh()

    def _cancel_delete(self) -> None:
        if self.view_model.cancel_delete():
            self.refresh()

    def _back(self) -> None:
        self.navigation_manager.goto(HomeView)
