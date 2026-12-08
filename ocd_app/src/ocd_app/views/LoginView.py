"""The Login / Register screen: a pseudo and a password sent to the API."""

from functools import partial
from typing import ClassVar

import pygame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Decor import Decor
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Loading import Loading
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.controls.TextField import TextField
from ocd_app.ui.controls.Ticker import Ticker
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Readable
from ocd_app.ui.Spacer import Spacer
from ocd_app.view_models.AuthMode import AuthMode
from ocd_app.view_models.LoginField import LoginField
from ocd_app.view_models.LoginViewModel import LoginMessage, LoginViewModel
from ocd_app.views.ComposedView import ComposedView
from pygame.surface import Surface


class LoginView(ComposedView):
    """
    The Login / Register screen: two text fields, a button to send them and one to switch
    between login and registration. An account is needed to play.

    Keys: Tab changes the field, Enter sends, Backspace erases. While the API checks the account,
    a loading veil covers the screen.

    Attributes:
        FIELD_WIDTH, FIELD_HEIGHT (int): The size of the form and of its fields, in pixels.
        TOGGLE_KEYS (dict[AuthMode, str]): The translation key of the switch button in each mode.
        MESSAGE_KEYS (dict[LoginMessage, str]): The translation key of each message.
        theme (Theme): The graphic charter, shared through the navigation manager.
        view_model (LoginViewModel): The typed texts and the result of the last sending.
        fields (dict[LoginField, TextField]): The text fields (a click focuses one).
        submit_button, toggle_button (ButtonNode): The actions of the screen.
    """

    FIELD_WIDTH: int = 360
    FIELD_HEIGHT: int = 44
    TOGGLE_KEYS: ClassVar[dict[AuthMode, str]] = {
        AuthMode.LOGIN: "auth_login_tab",
        AuthMode.REGISTER: "auth_register_tab",
    }
    SUBMIT_KEYS: ClassVar[dict[AuthMode, str]] = {
        AuthMode.LOGIN: "auth_login_submit",
        AuthMode.REGISTER: "auth_register_submit",
    }
    MESSAGE_KEYS: ClassVar[dict[LoginMessage, str]] = {
        LoginMessage.SESSION_EXPIRED: "auth_session_expired",
        LoginMessage.CREDENTIALS_REQUIRED: "auth_credentials_required",
        LoginMessage.WRONG_CREDENTIALS: "auth_wrong_credentials",
        LoginMessage.PSEUDO_TAKEN: "auth_pseudo_taken",
        LoginMessage.INVALID_PSEUDO: "auth_invalid_pseudo",
        LoginMessage.SERVER_UNREACHABLE: "auth_server_unreachable",
    }

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """
        Create the screen and draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = LoginViewModel(navigation_manager=navigation_manager)
        self.fields: dict[LoginField, TextField] = {}
        super().__init__(screen, navigation_manager)

    def compose(self) -> Node:
        """The title, the two fields, the buttons and the message, centered; the loading over them."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        grid = theme.GRID
        mode_text = vm.mode.map(lambda mode: text(f"auth_{mode.value}"))
        self.fields = {
            LoginField.PSEUDO: self._field(vm.pseudo, LoginField.PSEUDO),
            LoginField.PASSWORD: self._field(vm.password_display, LoginField.PASSWORD),
        }
        self.submit_button = ButtonNode(theme, mode_text, vm.submit, primary=True)
        self.toggle_button = ButtonNode(
            theme, vm.mode.map(lambda mode: text(self.TOGGLE_KEYS[mode])), vm.toggle_mode, height=5 * grid
        )
        message = vm.message.map(lambda message: text(self.MESSAGE_KEYS[message]) if message in self.MESSAGE_KEYS else "")
        form = Column(width=self.FIELD_WIDTH, padding=Insets(top=3 * grid), children=[
            Label(theme, mode_text, size=5 * grid, color=theme.CUIVRE_TEXTE, height=6 * grid),
            Spacer(height=3 * grid),
            self._field_label(LoginField.PSEUDO),
            self.fields[LoginField.PSEUDO],
            Spacer(height=12),
            self._field_label(LoginField.PASSWORD),
            self.fields[LoginField.PASSWORD],
            Spacer(height=3 * grid),
            self.submit_button,
            Spacer(height=10),
            Label(theme, message, size=2 * grid, color=theme.ROUGE_HORREUR_CLAIR, height=3 * grid),
            self.toggle_button,
        ])
        return Decor(theme, children=[
            Align(form, anchor="top"),
            Shortcut(pygame.K_TAB, vm.focus_next),
            Shortcut((pygame.K_RETURN, pygame.K_KP_ENTER), vm.submit),
            Ticker(vm.poll),
            Loading(theme, vm.mode.map(lambda mode: text(self.SUBMIT_KEYS[mode])), visible=vm.sending),
        ])

    def _field(self, value: Readable[str], field: LoginField) -> TextField:
        """A text field of the form, focused when the view model says so."""
        vm = self.view_model
        return TextField(
            self.theme,
            value,
            focused=vm.focused.map(lambda focused: focused is field),
            on_focus=partial(vm.focus, field),
            on_type=vm.type_text,
            on_erase=vm.erase,
            height=self.FIELD_HEIGHT,
        )

    def _field_label(self, field: LoginField) -> Node:
        """The name of a field, above it, against its left edge."""
        theme = self.theme
        return Label(
            theme,
            self.i18n.getValue(f"auth_field_{field.value}"),
            size=2 * theme.GRID,
            color=theme.GRIS_TEXTE,
            align="left",
            height=3 * theme.GRID,
        )
