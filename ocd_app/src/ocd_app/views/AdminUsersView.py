"""Administrator screen for listing, deleting and resetting player accounts."""

import pygame
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.HttpAdminService import AdminPlayer
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Decor import Decor
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.ListBox import ListBox
from ocd_app.ui.controls.Panel import Panel
from ocd_app.ui.controls.ScrollBar import ScrollBar
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.controls.TextField import TextField
from ocd_app.ui.controls.TextRow import TextRow
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Observable import Readable, computed
from ocd_app.ui.Row import Row
from ocd_app.ui.Spacer import Spacer
from ocd_app.view_models.AdminUsersViewModel import AdminStatus, AdminUsersViewModel
from ocd_app.views.ComposedView import ComposedView
from pygame.event import Event
from pygame.surface import Surface


class AdminUsersView(ComposedView):
    """
    Manage accounts through protected server routes: select an account in the list, then give it
    a new password, change its role or delete it (after a confirmation).

    The password field receives the keys after a click on it, until a click elsewhere.
    Escape cancels a deletion waiting for its confirmation, otherwise goes back to the main menu.

    Attributes:
        MARGIN (int): The space between the border of the window and the content.
        LIST_TOP (int): Where the list of the accounts starts.
        ROW_HEIGHT (int): The height of a line of the list.
        SCROLLBAR_WIDTH, SCROLLBAR_GAP (int): The scroll bar at the right of the list, and the space between them.
        PASSWORD_WIDTH (int): The width of the password field.
        theme (Theme): The graphic charter, shared through the navigation manager.
        view_model (AdminUsersViewModel): The accounts and the requests.
        player_list (ListBox): The accounts.
        scroll_bar (ScrollBar): Shows and moves the scroll of the list, when it does not fit.
        password_field (TextField): The new password of the selected account.
        set_button, role_button, delete_button (ButtonNode): The actions on the selected account.
        confirm_button, cancel_button (ButtonNode): Shown instead while a deletion waits for its confirmation.
        back_button (ButtonNode): Go back to the main menu.
    """

    MARGIN: int = 32
    LIST_TOP: int = 126
    ROW_HEIGHT: int = 42
    SCROLLBAR_WIDTH: int = 8
    SCROLLBAR_GAP: int = 12
    PASSWORD_WIDTH: int = 180

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """
        Create the screen, ask the API for the accounts, and draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = AdminUsersViewModel(IAuthService.instance(), navigation_manager=navigation_manager)
        super().__init__(screen, navigation_manager)

    def compose(self) -> Node:
        """The back button and the title, the list, the password and the actions, then the status."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        grid = theme.GRID
        rows: Readable[tuple[Node, ...]] = computed(
            lambda: tuple(
                TextRow(
                    theme,
                    self._player_label(player),
                    selected=player.id == vm.selected_id.value,
                    on_click=lambda index=index: vm.select_row(index),
                )
                for index, player in enumerate(vm.players.value)
            ),
            vm.players,
            vm.selected_id,
        )
        idle = vm.busy.map(lambda busy: not busy)
        normal = vm.confirming_delete.map(lambda confirming: not confirming)
        confirming = vm.confirming_delete

        self.back_button = ButtonNode(theme, "<", vm.back, width=64, height=56)
        self.player_list = ListBox(rows, row_height=self.ROW_HEIGHT)
        self.scroll_bar = ScrollBar(theme, self.player_list, width=self.SCROLLBAR_WIDTH)
        self.password_field = TextField(
            theme,
            vm.password.map(lambda password: "*" * len(password)),
            focused=vm.password_focused,
            placeholder=text("admin_password_hint"),
            on_focus=vm.focus_password,
            on_type=vm.type_password,
            on_erase=vm.erase_password,
            on_submit=vm.set_password,
            size=2 * grid,
            fill=theme.BOIS_SOMBRE,
            border=theme.CUIVRE,
            padding=12,
            width=self.PASSWORD_WIDTH,
        )
        self.set_button = ButtonNode(
            theme, text("admin_set_password"), vm.set_password, enabled=vm.can_set_password, visible=normal
        )
        self.role_button = ButtonNode(
            theme, vm.role_button_key.map(text), vm.toggle_admin_role, enabled=vm.can_toggle_admin_role, visible=normal
        )
        self.delete_button = ButtonNode(
            theme, text("admin_delete"), vm.ask_delete, enabled=vm.can_delete, visible=normal
        )
        self.confirm_button = ButtonNode(
            theme, text("admin_confirm"), vm.delete_selected, enabled=idle, visible=confirming
        )
        self.cancel_button = ButtonNode(theme, text("admin_cancel"), vm.cancel_delete, enabled=idle, visible=confirming)

        return Decor(theme, children=[
            Align(
                Label(theme, text("admin_title"), size=4 * grid, color=theme.OS_CLAIR, height=56),
                anchor="top",
                margin=Insets(top=self.MARGIN),
            ),
            Align(self.back_button, anchor="top-left", margin=Insets.all(self.MARGIN)),
            Column(padding=Insets(self.MARGIN, self.LIST_TOP, self.MARGIN, 3 * grid), children=[
                Row(gap=self.SCROLLBAR_GAP, children=[
                    Panel(theme, fill=theme.BOIS_SOMBRE, border=theme.CUIVRE, children=[self.player_list]),
                    self.scroll_bar,
                ]),
                Spacer(height=46),
                Row(height=theme.BUTTON_HEIGHT, gap=12, children=[
                    self.password_field,
                    Row(gap=grid, children=[
                        self.set_button,
                        self.role_button,
                        self.delete_button,
                        self.confirm_button,
                        self.cancel_button,
                        Spacer(visible=confirming),  # the two confirmation buttons keep the width of three
                    ]),
                ]),
                Spacer(height=12),
                Label(theme, vm.status.map(self._status_text), size=grid, color=theme.CUIVRE_TEXTE, height=12),
            ]),
            Shortcut(pygame.K_ESCAPE, vm.escape),
        ])

    def handle_event(self, event: Event) -> None:
        """A click focuses the password field when it is on it, and takes the focus away elsewhere."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not self.back_button.rect.collidepoint(event.pos):
            self.view_model.focus_password(self.password_field.rect.collidepoint(event.pos))
        super().handle_event(event)

    def _player_label(self, player: AdminPlayer) -> str:
        """The line of an account in the list: its pseudo, and its role for an administrator."""
        if player.is_admin:
            return f"{player.username}  ·  {self.i18n.getValue('admin_role')}"
        return player.username

    def _status_text(self, status: AdminStatus) -> str:
        key, code = status
        message = self.i18n.getValue(key)
        return message if code is None else message.format(status=code)
