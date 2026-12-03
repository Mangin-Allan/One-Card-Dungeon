"""State and menu actions of the Home screen, independent from pygame."""

from __future__ import annotations

from enum import Enum

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService


class HomeAction(Enum):
    """Actions requested by the home menu."""

    NONE = "none"
    PROFILE = "profile"
    NEW_GAME = "new_game"
    LEADERBOARD = "leaderboard"
    ADMIN_USERS = "admin_users"
    SETTING = "setting"
    QUIT = "quit"


class HomeMessage(Enum):
    """Semantic messages shown in the home menu."""

    NONE = "none"
    PARTY_LEADER_START_ONLY = "party_leader_start_only"
    PARTY_LEADER_LOAD_ONLY = "party_leader_load_only"


# class HomeMenuItem(Enum):
#     """The items of the home menu."""

#     NEW_GAME = "NEW GAME"
#     LOAD_GAME = "LOAD GAME"
#     LEADERBOARD = "LEADERBOARD"
#     SETTING = "SETTING"
#     QUIT = "QUIT"


class HomeViewModel:
    """
    Own the home menu state without depending on pygame.

    Attributes:
        navigation_manager (NavigationManager | None): Used to open the other screens (None in some tests).
        session (Session): Who is logged in, and their partner in a party.
        hovered_button (int): The index of the menu button under the mouse, -1 if none.
        profile_hovered (bool): Whether the mouse is on the profile icon.
        message (HomeMessage): The message shown in the footer.

    Methods:
        menu_items (property) -> tuple[HomeMenuItem, ...]:
            The menu items in their display order.
        profiles (property) -> tuple[str, ...]:
            The pseudos shown at the top: player 1, and player 2 in a party.
        update_hover(self, button_index: int, profile_hovered: bool) -> None:
            Store what is under the mouse.
        activate_profile(self) -> HomeAction:
            Click on the profile icon, which opens the profile popup.
        new_game, load_game, leaderboard, setting, quit (self) -> HomeAction:
            The action of each menu item.
        activate_button(self, index: int) -> HomeAction:
            Run the action of a menu item by its index.
        join_loaded_game(self) -> bool:
            The guest joins the game the leader has loaded.
    """

    def __init__(
        self, navigation_manager: NavigationManager | None = None, session: Session | None = None
    ) -> None:
        """
        Create the menu state, nothing hovered.

        Args:
            navigation_manager (NavigationManager | None): Used to open the other screens.
            session (Session | None): Who is logged in (the session of the shared auth service if not given).
        """
        self.navigation_manager = navigation_manager
        self.session = IAuthService.instance().session if session is None else session
        self.hovered_button = -1
        self.profile_hovered = False
        self.message = HomeMessage.NONE


    def update_hover(self, button_index: int, profile_hovered: bool) -> None:
        """
        Store the element currently under the mouse cursor.

        Args:
            button_index (int): The index of the hovered menu button, -1 if none.
            profile_hovered (bool): Whether the mouse is on the profile icon.
        """
        self.hovered_button = button_index
        self.profile_hovered = profile_hovered

    @property
    def profiles(self) -> tuple[str, ...]:
        """The pseudos shown at the top: player 1, and player 2 when in a party."""
        return tuple(pseudo for pseudo in (self.session.player, self.session.partner) if pseudo is not None)

    @property
    def party_leader(self) -> str | None:
        """The leader's pseudo when the current two-player party is known."""
        if not self.session.player or not self.session.partner:
            return None
        from ocd_app.shared.IPartyService import IPartyService

        leader = getattr(IPartyService.instance(), "party", {}).get("leader")
        return leader if isinstance(leader, str) and leader in self.profiles else None

    @property
    def is_guest_in_party(self) -> bool:
        """True si le joueur est dans un groupe mais n'en est pas le chef."""
        if not self.session.player or not self.session.partner:
            return False
        from ocd_app.shared.IPartyService import IPartyService
        party = getattr(IPartyService.instance(), "party", {})
        leader = party.get("leader")
        return bool(leader and leader != self.session.player)

    def activate_profile(self) -> HomeAction:
        """Ask to open the profile popup (search a player, create a party)."""
        return HomeAction.PROFILE

    def new_game(self) -> HomeAction:
        """Navigate to the New Game screen (solo or 2-player co-op)."""
        if self.is_guest_in_party:
            self.message = HomeMessage.PARTY_LEADER_START_ONLY
            return HomeAction.NONE

        if self.session.player and self.session.partner:
            from ocd_app.shared.IPartyService import IPartyService
            service = IPartyService.instance()
            if hasattr(service, "set_launch_mode"):
                service.set_launch_mode("newGame")

        if self.navigation_manager is not None:
            from ocd_app.views.NewGameView import NewGameView
            count = 2 if self.session.partner else 1
            self.navigation_manager.goto(lambda screen, mgr: NewGameView(screen, mgr, player_count=count))
        return HomeAction.NEW_GAME

    def load_game(self) -> HomeAction:
        """Request the Load Game screen: the leader only, the guest waits in the main menu."""
        if self.is_guest_in_party:
            self.message = HomeMessage.PARTY_LEADER_LOAD_ONLY
            return HomeAction.NONE

        if self.navigation_manager is not None:
            from ocd_app.views.LoadGameView import LoadGameView
            self.navigation_manager.goto(LoadGameView)
        return HomeAction.NONE

    def join_loaded_game(self) -> bool:
        """
        Join the game the game server sends the player to, from the main menu: the game the leader
        has loaded (the guest stays in the main menu meanwhile), or the game the player was in
        before a crash, which waits for them for a while.

        Returns:
            bool: True if the game is opened.
        """
        if self.navigation_manager is None or not self.session.partner:
            return False
        from ocd_app.shared.IPartyService import IPartyService
        from ocd_app.view_models.RemoteGameLauncher import RemoteGameLauncher

        service = IPartyService.instance()
        ready = service.game_ready_event
        if not ready or not ready.get("save_data"):
            return False
        service.game_ready_event = None
        return RemoteGameLauncher.open_saved_game(self.navigation_manager, ready)

    def leaderboard(self) -> HomeAction:
        """Navigate to the Leaderboard screen."""
        if self.navigation_manager is not None:
            from ocd_app.views.LeaderboardView import LeaderboardView

            self.navigation_manager.goto(LeaderboardView)
        return HomeAction.LEADERBOARD

    def setting(self) -> HomeAction:
        """Navigate to the Settings screen."""
        if self.navigation_manager is not None:
            from ocd_app.views.SettingsView import SettingsView

            self.navigation_manager.goto(SettingsView)
        return HomeAction.SETTING

    def quit(self) -> HomeAction:
        """Request application shutdown."""
        return HomeAction.QUIT

    def activate_button(self, index: int) -> HomeAction:
        """
        Dispatch a button index to its dedicated menu action.

        Args:
            index (int): The index of the button, in the order of menu_items.

        Returns:
            HomeAction: What the view has to do, NONE for an unknown index.
        """
        actions = (
            self.new_game,
            self.load_game,
            self.leaderboard,
        )
        if self.session.is_admin:
            actions += (self.admin_users,)
        actions += (self.setting, self.quit)
        if not 0 <= index < len(actions):
            return HomeAction.NONE
        return actions[index]()

    def admin_users(self) -> HomeAction:
        """Navigate to administrator account management."""
        if not self.session.is_admin:
            return HomeAction.NONE
        if self.navigation_manager is not None:
            from ocd_app.views.AdminUsersView import AdminUsersView

            self.navigation_manager.goto(AdminUsersView)
        return HomeAction.ADMIN_USERS
