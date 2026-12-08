"""The main menu of the game."""

from functools import partial
from typing import ClassVar

import pygame
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.InternationalisationService import InternationalisationService
from ocd_app.services.Themes import Theme
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.ui.Align import Align
from ocd_app.ui.Column import Column
from ocd_app.ui.controls.ButtonNode import ButtonNode
from ocd_app.ui.controls.Decor import Decor
from ocd_app.ui.controls.Dynamic import Dynamic
from ocd_app.ui.controls.Label import Label
from ocd_app.ui.controls.Loading import Loading
from ocd_app.ui.controls.Modal import Modal
from ocd_app.ui.controls.Shortcut import Shortcut
from ocd_app.ui.controls.Ticker import Ticker
from ocd_app.ui.Insets import Insets
from ocd_app.ui.Node import Node
from ocd_app.ui.Row import Row
from ocd_app.ui.Spacer import Spacer
from ocd_app.view_models.HomeViewModel import (
    HomeMenuItem,
    HomeMessage,
    HomeViewModel,
    PartyInvite,
)
from ocd_app.view_models.ProfilePopupViewModel import ProfilePopupViewModel
from ocd_app.views.ComposedView import ComposedView
from ocd_app.views.home.InvitePopup import InvitePopup
from ocd_app.views.home.MenuButton import MenuButton
from ocd_app.views.home.PartyProfiles import PartyProfiles
from ocd_app.views.home.ProfilePopup import ProfilePopup
from pygame.surface import Surface


class HomeView(ComposedView):
    """
    Main menu styled after the game's used-copper-and-pixel design.

    Swords appear around the hovered game buttons, and blood around the hovered Quit button.
    The profile icons at the top right show player 1, and player 2 in a party (coop).
    A click on them opens the profile popup, to invite a player. An invite received from another
    player opens its own popup. Escape closes the game.

    Attributes:
        MENU_WIDTH (int): The width of the menu buttons.
        MENU_KEYS (dict[HomeMenuItem, str]): The translation key of each menu item.
        MESSAGE_KEYS (dict[HomeMessage, str]): The translation key of each footer message.
        view_model (HomeViewModel): The state of the menu.
        theme (Theme): The graphic charter.
        buttons (list[MenuButton]): The menu buttons, in the order of the menu items.
        party_profiles (PartyProfiles): The profiles of the players.
        logout_button (ButtonNode): Logs out (hidden when nobody is logged in).
    """

    MENU_WIDTH: int = 390
    MENU_KEYS: ClassVar[dict[HomeMenuItem, str]] = {
        HomeMenuItem.NEW_GAME: "home_new_game_button",
        HomeMenuItem.LOAD_GAME: "home_load_game_button",
        HomeMenuItem.LEADERBOARD: "home_leaderboard_button",
        HomeMenuItem.ADMIN_USERS: "home_admin_users_button",
        HomeMenuItem.SETTINGS: "home_setting_button",
        HomeMenuItem.QUIT: "home_quit_button",
    }
    MESSAGE_KEYS: ClassVar[dict[HomeMessage, str]] = {
        HomeMessage.PARTY_LEADER_START_ONLY: "home_party_leader_start_only",
        HomeMessage.PARTY_LEADER_LOAD_ONLY: "home_party_leader_load_only",
    }
    SWORD_ITEMS: ClassVar[frozenset[HomeMenuItem]] = frozenset({HomeMenuItem.NEW_GAME, HomeMenuItem.LOAD_GAME})

    def __init__(self, screen: Surface, navigation_manager: NavigationManager) -> None:
        """
        Create the menu and draw it.

        Args:
            screen (Surface): The surface on which the view is displayed.
            navigation_manager (NavigationManager): The manager used to change view.
        """
        self.theme: Theme = navigation_manager.theme
        self.i18n = InternationalisationService.getInstance()
        self.view_model = HomeViewModel(navigation_manager, on_quit=self._quit)
        if self.view_model.session.player:
            IPartyService.instance()  # joins the lobby as soon as the player reaches the menu
        self.view_model.refresh_profiles()
        self._sword = self._asset("attack", 32)
        self._logout_icon = self._asset("logout", 24)
        self.buttons: list[MenuButton] = []
        super().__init__(screen, navigation_manager)

    @staticmethod
    def _asset(name: str, size: int) -> Surface:
        """A picture of the assets, scaled to a square."""
        raw = AssetManager.instance().get(name)
        if raw is None:
            raise FileNotFoundError(f"L'asset '{name}' est introuvable dans l'AssetManager.")
        return pygame.transform.scale(raw.convert_alpha(), (size, size))

    def compose(self) -> Node:
        """The title, the menu, the profiles and the footer; the popups and the loading over them."""
        theme, vm, text = self.theme, self.view_model, self.i18n.getValue
        grid = theme.GRID
        self.buttons = [
            MenuButton(
                theme,
                text(self.MENU_KEYS[item]),
                partial(self.view_model.activate, item),
                danger=item is HomeMenuItem.QUIT,
                sword=self._sword if item in self.SWORD_ITEMS else None,
                width=self.MENU_WIDTH,
            )
            for item in vm.menu_items
        ]
        self.party_profiles = PartyProfiles(theme, vm.profiles, vm.leader, vm.activate_profile)
        self.logout_button = ButtonNode(
            theme, "", vm.logout, icon=self._logout_icon, width=50, height=50, visible=bool(vm.session.player)
        )
        message = vm.message.map(lambda message: text(self.MESSAGE_KEYS[message]) if message in self.MESSAGE_KEYS else "")
        return Decor(theme, children=[
            Column(padding=Insets(top=72, bottom=46), children=[
                Label(theme, text("home_title_one_card"), size=5 * grid, color=theme.OS_CLAIR, height=5 * grid),
                Label(theme, text("home_title_dungeon"), size=5 * grid, color=theme.OS_CLAIR, height=5 * grid),
                Spacer(height=50),
                Column(gap=grid, max_fill_height=theme.BUTTON_HEIGHT, children=self.buttons),
            ]),
            Align(
                Row(height=2 * grid, children=[
                    Label(theme, text("home_copyright"), size=2 * grid, color=theme.GRIS_TEXTE, align="left"),
                    Label(theme, message, size=grid, color=theme.CUIVRE_TEXTE, align="right"),
                ]),
                anchor="bottom",
                margin=Insets(30, 0, 30, 14),
            ),
            Align(self.party_profiles, anchor="top-right"),
            Align(self.logout_button, anchor="top-left", margin=Insets.all(2 * grid)),
            Shortcut(pygame.K_ESCAPE, self._quit),
            Ticker(vm.poll),
            # Over the menu, in this order: an invite, the profile popup, the loading.
            Dynamic(vm.invite, self._invite_popup),
            Dynamic(vm.profile_popup, self._profile_popup),
            Loading(theme, text("home_joining"), visible=vm.joining),
        ])

    def _invite_popup(self, invite: PartyInvite | None) -> Node | None:
        if invite is None:
            return None
        return Modal(Align(InvitePopup(self.theme, self.view_model, invite)))

    def _profile_popup(self, popup: ProfilePopupViewModel | None) -> Node | None:
        if popup is None:
            return None
        return Modal(Align(ProfilePopup(self.theme, popup)))

    @staticmethod
    def _quit() -> None:
        pygame.event.post(pygame.event.Event(pygame.QUIT))
