"""The Login / Register screen: a pseudo and a password sent to the server (a fake one for now)."""

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Themes import Color, Theme
from ocd_app.view_models.LoginViewModel import (
    AuthMode,
    LoginAction,
    LoginField,
    LoginViewModel,
)
from ocd_app.views.AbcView import AbcView
from pygame import Rect, Surface
from pygame.event import Event

_TOGGLE_LABELS: dict[AuthMode, str] = {
    AuthMode.LOGIN: "NO ACCOUNT? REGISTER",
    AuthMode.REGISTER: "HAVE AN ACCOUNT? LOGIN",
}


class LoginView(AbcView):
    """
    The Login / Register screen: two text fields, a button to send them, one to switch
    between login and registration, and one to play without an account.

    Keys: Tab changes the field, Enter sends, Backspace erases, Escape plays without an account.

    Attributes:
        FIELD_WIDTH, FIELD_HEIGHT, TITLE_Y, PSEUDO_Y, PASSWORD_Y, SUBMIT_Y, MESSAGE_Y (int): The layout, in pixels.
        theme (Theme): The graphic charter, shared through the navigation manager.
        view_model (LoginViewModel): The typed texts and the result of the last sending.
        field_rects (dict[LoginField, Rect]): Where each text field is drawn (a click focuses it).
        submit_button, toggle_button, skip_button (Button): The actions of the screen.
        buttons (list[Button]): Every button of the screen.

    Methods:
        handle_event(self, event: Event) -> None:
            Change the state from an event, then redraw only the regions that changed.
        draw(self) -> None:
            Draw the whole screen from the state.
    """

    FIELD_WIDTH: int = 360
    FIELD_HEIGHT: int = 44
    TITLE_Y: int = 24
    PSEUDO_Y: int = 120
    PASSWORD_Y: int = 200
    SUBMIT_Y: int = 268
    MESSAGE_Y: int = 330

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """
        Create the screen: compute the layout once, then let AbcView draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.theme: Theme = navigation_manager.theme
        self.view_model = LoginViewModel(navigation_manager.auth, navigation_manager.session)
        width, height = screen.get_size()
        theme = self.theme
        left = (width - self.FIELD_WIDTH) // 2

        self.field_rects: dict[LoginField, Rect] = {
            LoginField.PSEUDO: Rect(left, self.PSEUDO_Y, self.FIELD_WIDTH, self.FIELD_HEIGHT),
            LoginField.PASSWORD: Rect(left, self.PASSWORD_Y, self.FIELD_WIDTH, self.FIELD_HEIGHT),
        }
        self.submit_button = Button(
            Rect(left, self.SUBMIT_Y, self.FIELD_WIDTH, theme.BUTTON_HEIGHT), theme, "", self._submit, primary=True
        )
        self.toggle_button = Button(
            Rect(left, self.MESSAGE_Y + 3 * theme.GRID, self.FIELD_WIDTH, 5 * theme.GRID), theme, "", self._toggle
        )
        skip_rect = Rect(0, 0, 220, 5 * theme.GRID)
        skip_rect.midbottom = (width // 2, height - 2 * theme.GRID)
        self.skip_button = Button(skip_rect, theme, "PLAY OFFLINE", self._skip)
        self.buttons: list[Button] = [self.submit_button, self.toggle_button, self.skip_button]

        self._title_area = Rect(0, self.TITLE_Y, width, theme.GRID * 6)
        self._message_area = Rect(0, self.MESSAGE_Y, width, theme.GRID * 3)
        self._labels = {
            field: self._render(field.value.upper(), theme.GRID * 2, theme.GRIS_TEXTE) for field in LoginField
        }

        self._sync_buttons()
        super().__init__(screen, navigation_manager)

    # --- events ----------------------------------------------------------------

    def handle_event(self, event: Event) -> None:
        """
        Change the state from an event, then redraw only the regions that changed.

        Args:
            event (Event): The Pygame event to process.
        """
        if event.type == pygame.MOUSEMOTION:
            self.refresh_rects([button.rect for button in self.buttons if button.update_hover(event.pos)])
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._click(event.pos)
        elif event.type == pygame.TEXTINPUT:
            if self.view_model.type_text(event.text):
                self.refresh_rects([self.field_rects[self.view_model.focused]])
        elif event.type == pygame.KEYDOWN:
            self._key(event.key)

    def _click(self, position: tuple[int, int]) -> None:
        """Focus the clicked field, or click the button under the mouse."""
        for field, rect in self.field_rects.items():
            if rect.collidepoint(position):
                if self.view_model.focus(field):
                    self.refresh_rects(self.field_rects.values())
                return
        for button in self.buttons:
            if button.click(position):
                return

    def _key(self, key: int) -> None:
        """Handle the keys that are not text."""
        if key == pygame.K_BACKSPACE:
            if self.view_model.erase():
                self.refresh_rects([self.field_rects[self.view_model.focused]])
        elif key == pygame.K_TAB:
            self.view_model.focus_next()
            self.refresh_rects(self.field_rects.values())
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._submit()
        elif key == pygame.K_ESCAPE:
            self._skip()

    # --- actions -----------------------------------------------------------------

    def _submit(self) -> None:
        """Send the form: go to the home screen when logged in, show the message otherwise."""
        if self.view_model.submit() is LoginAction.LOGGED_IN:
            self._go_home()
            return
        self.refresh_rects([self._message_area, self.field_rects[LoginField.PASSWORD]])

    def _toggle(self) -> None:
        """Switch between login and registration: the title, the buttons and the message change."""
        self.view_model.toggle_mode()
        self._sync_buttons()
        self.refresh_rects([self._title_area, self._message_area, self.submit_button.rect, self.toggle_button.rect])

    def _skip(self) -> None:
        """Play without an account."""
        if self.view_model.skip() is LoginAction.SKIP:
            self._go_home()

    def _go_home(self) -> None:
        """Open the home screen, which draws the whole screen."""
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)

    def _sync_buttons(self) -> None:
        """Copy the mode into the labels of the buttons."""
        self.submit_button.label = self.view_model.mode.value
        self.toggle_button.label = _TOGGLE_LABELS[self.view_model.mode]

    # --- drawing -------------------------------------------------------------------

    def draw(self) -> None:
        """Draw the whole screen from the state only."""
        theme = self.theme
        width = self.screen.get_width()
        self.screen.fill(theme.CHARBON)
        PixelFrame(self.screen.get_rect(), theme).draw(self.screen)

        title = self._render(self.view_model.mode.value, theme.GRID * 5, theme.CUIVRE_TEXTE)
        self.screen.blit(title, title.get_rect(midtop=(width // 2, self.TITLE_Y)))

        texts = {LoginField.PSEUDO: self.view_model.pseudo, LoginField.PASSWORD: self.view_model.password_display}
        for field, rect in self.field_rects.items():
            self._draw_field(rect, self._labels[field], texts[field], field is self.view_model.focused)

        if self.view_model.message:
            message = self._render(self.view_model.message, theme.GRID * 2, theme.ROUGE_HORREUR_CLAIR)
            self.screen.blit(message, message.get_rect(center=self._message_area.center))

        for button in self.buttons:
            button.draw(self.screen)

    def _draw_field(self, rect: Rect, label: Surface, text: str, focused: bool) -> None:
        """Draw a text field with its label above it and a cursor when it is focused."""
        theme = self.theme
        self.screen.blit(label, label.get_rect(bottomleft=(rect.left, rect.top - theme.GRID // 2)))
        border = theme.CUIVRE_CLAIR if focused else theme.GRIS_BORD
        PixelFrame(rect, theme, theme.FER_NOIR, border, decorative_corners=False).draw(self.screen)
        shown = text + ("_" if focused else "")
        rendered = self._render(shown, theme.GRID * 2 + 4, theme.OS_CLAIR)
        self.screen.blit(rendered, rendered.get_rect(midleft=(rect.left + theme.GRID * 2, rect.centery)))

    def _render(self, text: str, size: int, color: Color) -> Surface:
        """Render a text with the pixel font of the theme."""
        return self.theme.get_font(size).render(text, True, color)
