"""The Login / Register screen: a pseudo and a password sent to the API."""

import pygame
from ocd_app.components.Button import Button
from ocd_app.components.LoadingOverlay import LoadingOverlay
from ocd_app.components.PixelFrame import PixelFrame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Color, Theme
from ocd_app.view_models.AuthMode import AuthMode
from ocd_app.view_models.LoginField import LoginField
from ocd_app.view_models.LoginViewModel import LoginMessage, LoginViewModel
from ocd_app.views.AbcView import AbcView
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

_TOGGLE_LABELS: dict[AuthMode, str] = {
    AuthMode.LOGIN: "login_tab",
    AuthMode.REGISTER: "register_tab",
}
_MESSAGE_KEYS: dict[LoginMessage, str] = {
    LoginMessage.SESSION_EXPIRED: "auth_session_expired",
    LoginMessage.CREDENTIALS_REQUIRED: "auth_credentials_required",
    LoginMessage.WRONG_CREDENTIALS: "auth_wrong_credentials",
    LoginMessage.PSEUDO_TAKEN: "auth_pseudo_taken",
    LoginMessage.INVALID_PSEUDO: "auth_invalid_pseudo",
    LoginMessage.SERVER_UNREACHABLE: "auth_server_unreachable",
}


class LoginView(AbcView):
    """
    The Login / Register screen: two text fields, a button to send them and one to switch
    between login and registration. An account is needed to play.

    Keys: Tab changes the field, Enter sends, Backspace erases.

    Attributes:
        FIELD_WIDTH, FIELD_HEIGHT, TITLE_Y, PSEUDO_Y, PASSWORD_Y, SUBMIT_Y, MESSAGE_Y (int): The layout, in pixels.
        theme (Theme): The graphic charter, shared through the navigation manager.
        view_model (LoginViewModel): The typed texts and the result of the last sending.
        field_rects (dict[LoginField, Rect]): Where each text field is drawn (a click focuses it).
        submit_button, toggle_button (Button): The actions of the screen.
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
        self.i18n = InternationalisationService.getInstance()
        self.view_model = LoginViewModel()
        width = screen.get_width()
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
        self.buttons: list[Button] = [self.submit_button, self.toggle_button]

        self._title_area = Rect(0, self.TITLE_Y, width, theme.GRID * 6)
        self._message_area = Rect(0, self.MESSAGE_Y, width, theme.GRID * 3)
        self._labels = {
            field: self._render(self.i18n.getValue("auth_field_"+field.value), theme.GRID * 2, theme.GRIS_TEXTE) for field in LoginField
        }

        # Shown while the API checks the account (the request runs in the background)
        self._loading: LoadingOverlay | None = None

        self._sync_buttons()
        super().__init__(screen, navigation_manager)

    # --- events ----------------------------------------------------------------

    def handle_event(self, event: Event) -> None:
        """
        Change the state from an event, then redraw only the regions that changed.

        Args:
            event (Event): The Pygame event to process.
        """
        if self._loading is not None:
            return  # nothing can be typed nor sent while the account is checked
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

    # --- actions -----------------------------------------------------------------

    def _submit(self) -> None:
        """Send the form in the background, with a loading meanwhile (see update)."""
        if self.view_model.submit():
            label = self.i18n.getValue("auth_login_submit") if self.view_model.mode is AuthMode.LOGIN else self.i18n.getValue("auth_register_submit")
            self._loading = LoadingOverlay(self.theme, label)
            self.refresh()
            return
        self.refresh_rects([self._message_area, self.field_rects[LoginField.PASSWORD]])

    def update(self, dt_ms: int) -> None:
        """
        Animate the loading, and apply the answer of the API once it came: the home screen when
        logged in, the message otherwise.

        Args:
            dt_ms (int): The time since the last frame, in milliseconds.
        """
        if self._loading is None:
            return
        logged_in = self.view_model.finish()
        if logged_in is True:
            self._go_home()
        elif logged_in is False:
            self._loading = None
            self.refresh()
        elif self._loading.update(dt_ms):
            self.refresh()

    def _toggle(self) -> None:
        """Switch between login and registration: the title, the buttons and the message change."""
        self.view_model.toggle_mode()
        self._sync_buttons()
        self.refresh_rects([self._title_area, self._message_area, self.submit_button.rect, self.toggle_button.rect])

    def _go_home(self) -> None:
        """Open the home screen, which draws the whole screen."""
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)

    def _sync_buttons(self) -> None:
        """Copy the mode into the labels of the buttons."""
        self.submit_button.label = self.i18n.getValue(f"auth_{self.view_model.mode.value}")
        self.toggle_button.label = self.i18n.getValue("auth_"+_TOGGLE_LABELS[self.view_model.mode]) 

    # --- drawing -------------------------------------------------------------------

    def draw(self) -> None:
        """Draw the whole screen from the state only."""
        theme = self.theme
        width = self.screen.get_width()
        self._draw_decor()

        title = self._render(self.i18n.getValue("auth_"+self.view_model.mode.value) , theme.GRID * 5, theme.CUIVRE_TEXTE)
        self.screen.blit(title, title.get_rect(midtop=(width // 2, self.TITLE_Y)))

        texts = {LoginField.PSEUDO: self.view_model.pseudo, LoginField.PASSWORD: self.view_model.password_display}
        for field, rect in self.field_rects.items():
            self._draw_field(rect, self._labels[field], texts[field], field is self.view_model.focused)

        if self.view_model.message is not LoginMessage.NONE:
            message_text = self.i18n.getValue(_MESSAGE_KEYS[self.view_model.message])
            message = self._render(message_text, theme.GRID * 2, theme.ROUGE_HORREUR_CLAIR)
            self.screen.blit(message, message.get_rect(center=self._message_area.center))

        for button in self.buttons:
            button.draw(self.screen)

        if self._loading is not None:
            self._loading.draw(self.screen)

    def _draw_field(self, rect: Rect, label: Surface, text: str, focused: bool) -> None:
        """Draw a text field with its label above it and a cursor when it is focused."""
        theme = self.theme
        self.screen.blit(label, label.get_rect(bottomleft=(rect.left, rect.top - theme.GRID // 2)))
        border = theme.CUIVRE_CLAIR if focused else theme.GRIS_BORD
        PixelFrame(rect, theme, theme.FER_NOIR, border, decorative_corners=False).draw(self.screen)
        shown = text + ("_" if focused else "")
        rendered = self._render(shown, theme.GRID * 2 + 4, theme.OS_CLAIR)
        padding = theme.GRID * 2
        text_clip = rect.inflate(-2 * padding, 0)
        old_clip = self.screen.get_clip()
        self.screen.set_clip(text_clip)
        text_left = text_clip.left + min(0, text_clip.width - rendered.get_width())
        self.screen.blit(
            rendered,
            (text_left, rect.centery - rendered.get_height() // 2),
        )
        self.screen.set_clip(old_clip)

    def _render(self, text: str, size: int, color: Color) -> Surface:
        """Render a text with the pixel font of the theme."""
        return self.theme.get_font(size).render(text, False, color)
