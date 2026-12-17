"""State and menu actions of the Home screen, independent from pygame."""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum
from typing import Any

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.PartyInvite import PartyInvite
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Observable import Observable, Readable, computed
from ocd_app.view_models.InvitePopupViewModel import InvitePopupViewModel
from ocd_app.view_models.ProfilePopupViewModel import ProfilePopupViewModel


class HomeMessage(Enum):
    """Semantic messages shown in the home menu."""

    NONE = "none"
    PARTY_LEADER_START_ONLY = "party_leader_start_only"
    PARTY_LEADER_LOAD_ONLY = "party_leader_load_only"


class HomeMenuItem(Enum):
    """The items of the home menu."""

    NEW_GAME = "new_game"
    LOAD_GAME = "load_game"
    LEADERBOARD = "leaderboard"
    ADMIN_USERS = "admin_users"
    SETTINGS = "settings"
    QUIT = "quit"


class HomeViewModel:
    """
    Own the home menu state without depending on pygame.

    Once a player is logged in, it follows the lobby (``tasks``): the invites received, the
    partner who joins or leaves, the game the leader opens. What arrived while the player was
    on another screen is handled at the first frame of the menu.

    Attributes:
        navigation_manager (NavigationManager | None): Used to open the other screens (None in some tests).
        on_quit (Callable[[], None] | None): Closes the game (given by the view).
        session (Session): Who is logged in, and their partner in a party.
        message (Observable[HomeMessage]): The message shown in the footer.
        profiles (Observable[tuple[str, ...]]): The pseudos shown at the top: player 1, and player 2 in a party.
        leader (Observable[str | None]): The pseudo of the leader of the party, None alone.
        profile_popup (Observable[ProfilePopupViewModel | None]): The open profile popup.
        invite (Readable[PartyInvite | None]): The invite waiting for an answer (the first one
            received, once the profile popup is closed).
        invite_popup (Readable[InvitePopupViewModel | None]): The popup that answers that invite.
        joining (Observable[bool]): Whether the player waits to join the party they accepted.
        leaving (Observable[bool]): Whether the player waits for the party to be left, to log out.
        tasks (Tasks): What the menu follows in the lobby (cancelled when the screen goes away).

    Methods:
        menu_items (property) -> tuple[HomeMenuItem, ...]:
            The menu items in their display order.
        activate(self, item: HomeMenuItem) -> None:
            Run the action of a menu item.
        activate_profile(self) -> None:
            Open the profile popup.
        new_game, load_game, leaderboard, admin_users, setting, quit (self) -> None:
            The action of each menu item.
        logout(self) -> None:
            Leave the party and the session, then open the login screen.
        join_loaded_game(self) -> bool:
            The guest joins the game the leader has loaded.
    """

    def __init__(
        self,
        navigation_manager: NavigationManager | None = None,
        session: Session | None = None,
        party_service: IPartyService | None = None,
        on_quit: Callable[[], None] | None = None,
    ) -> None:
        """
        Create the menu state.

        Args:
            navigation_manager (NavigationManager | None): Used to open the other screens.
            session (Session | None): Who is logged in (the session of the shared auth service if not given).
            party_service (IPartyService | None): The lobby (the shared service, when first needed, if not given).
            on_quit (Callable[[], None] | None): Closes the game: the view knows how.
        """
        self.navigation_manager = navigation_manager
        self.on_quit = on_quit
        self.session = IAuthService.instance().session if session is None else session
        self._party_service = party_service
        self.message: Observable[HomeMessage] = Observable(HomeMessage.NONE)
        self.profiles: Observable[tuple[str, ...]] = Observable(self._profiles())
        self.leader: Observable[str | None] = Observable(None)  # read from the lobby by refresh_profiles
        self.profile_popup: Observable[ProfilePopupViewModel | None] = Observable(None)
        self.joining: Observable[bool] = Observable(False)
        self.leaving: Observable[bool] = Observable(False)
        self.tasks = Tasks()
        invites: Readable[tuple[PartyInvite, ...]] = Observable(())
        if self.session.player:  # the lobby is only joined once logged in
            service = self.party_service
            invites = service.invites
            self.tasks.watch(service.party_state, self._on_party, now=False)
            self.tasks.watch(service.game_ready, self._on_game_ready, now=False)
            self.tasks.watch(service.connected, self._on_connected, now=False)
            self._follow_partner(service.party)
            # What came while the player was elsewhere: not while the menu is being built.
            self.tasks.later(lambda: self._on_party(self.party_service.party))
        self.invite: Readable[PartyInvite | None] = computed(
            lambda: invites.value[0] if invites.value and self.profile_popup.value is None else None,
            invites,
            self.profile_popup,
        )
        self.invite_popup: Readable[InvitePopupViewModel | None] = self.invite.map(self._invite_popup)

    @property
    def party_service(self) -> IPartyService:
        """The lobby: the one given, otherwise the shared one (a new one after a log out)."""
        return IPartyService.instance() if self._party_service is None else self._party_service

    # --- profiles -------------------------------------------------------------------

    def _profiles(self) -> tuple[str, ...]:
        return tuple(pseudo for pseudo in (self.session.player, self.session.partner) if pseudo is not None)

    def refresh_profiles(self) -> None:
        """Show the players of the session and the leader of their party (nothing is redrawn if unchanged)."""
        self.profiles.value = self._profiles()
        self.leader.value = self.party_leader

    @property
    def party_leader(self) -> str | None:
        """The leader's pseudo when the current two-player party is known."""
        if not self.session.player or not self.session.partner:
            return None
        leader = self.party_service.party.get("leader")
        return leader if isinstance(leader, str) and leader in self._profiles() else None

    @property
    def is_guest_in_party(self) -> bool:
        """True si le joueur est dans un groupe mais n'en est pas le chef."""
        if not self.session.player or not self.session.partner:
            return False
        leader = self.party_service.party.get("leader")
        return bool(leader and leader != self.session.player)

    def activate_profile(self) -> None:
        """Open the profile popup (invite a player, leave the party)."""
        self.profile_popup.value = ProfilePopupViewModel(
            self.party_service, self.session, on_closed=self._close_profile, tasks=self.tasks.child()
        )

    def _close_profile(self) -> None:
        self.profile_popup.value = None
        self.refresh_profiles()  # a partner may have joined or left

    # --- menu -----------------------------------------------------------------------

    @property
    def menu_items(self) -> tuple[HomeMenuItem, ...]:
        """The items of the menu, in their display order (the administration for the administrators only)."""
        admin = (HomeMenuItem.ADMIN_USERS,) if self.session.is_admin else ()
        return (
            HomeMenuItem.NEW_GAME,
            HomeMenuItem.LOAD_GAME,
            HomeMenuItem.LEADERBOARD,
            *admin,
            HomeMenuItem.SETTINGS,
            HomeMenuItem.QUIT,
        )

    def activate(self, item: HomeMenuItem) -> None:
        """
        Run the action of a menu item.

        Args:
            item (HomeMenuItem): The clicked item.
        """
        actions: dict[HomeMenuItem, Callable[[], None]] = {
            HomeMenuItem.NEW_GAME: self.new_game,
            HomeMenuItem.LOAD_GAME: self.load_game,
            HomeMenuItem.LEADERBOARD: self.leaderboard,
            HomeMenuItem.ADMIN_USERS: self.admin_users,
            HomeMenuItem.SETTINGS: self.setting,
            HomeMenuItem.QUIT: self.quit,
        }
        actions[item]()

    def new_game(self) -> None:
        """Navigate to the New Game screen (solo or 2-player co-op)."""
        if self.is_guest_in_party:
            self.message.value = HomeMessage.PARTY_LEADER_START_ONLY
            return

        if self.session.player and self.session.partner:
            self.party_service.set_launch_mode("newGame")

        if self.navigation_manager is not None:
            from ocd_app.views.NewGameView import NewGameView
            count = 2 if self.session.partner else 1
            self.navigation_manager.goto(lambda screen, mgr: NewGameView(screen, mgr, player_count=count))

    def load_game(self) -> None:
        """Request the Load Game screen: the leader only, the guest waits in the main menu."""
        if self.is_guest_in_party:
            self.message.value = HomeMessage.PARTY_LEADER_LOAD_ONLY
            return

        if self.navigation_manager is not None:
            from ocd_app.views.LoadGameView import LoadGameView
            self.navigation_manager.goto(LoadGameView)

    def leaderboard(self) -> None:
        """Navigate to the Leaderboard screen."""
        if self.navigation_manager is not None:
            from ocd_app.views.LeaderboardView import LeaderboardView

            self.navigation_manager.goto(LeaderboardView)

    def admin_users(self) -> None:
        """Navigate to administrator account management."""
        if not self.session.is_admin:
            return
        if self.navigation_manager is not None:
            from ocd_app.views.AdminUsersView import AdminUsersView

            self.navigation_manager.goto(AdminUsersView)

    def setting(self) -> None:
        """Navigate to the Settings screen."""
        if self.navigation_manager is not None:
            from ocd_app.views.SettingsView import SettingsView

            self.navigation_manager.goto(SettingsView)

    def quit(self) -> None:
        """Close the game."""
        if self.on_quit is not None:
            self.on_quit()

    # --- session and party ----------------------------------------------------------

    def logout(self) -> None:
        """
        Dissolve the party if needed (in the background: the server has a moment to answer),
        then return to login even if the server is unavailable.
        """
        if self.leaving.value:
            return
        if IAuthService.instance().session.partner is None:
            self._end_session()
            return
        self.leaving.value = True
        self.tasks.run(
            self.party_service.leave_party_and_wait,
            lambda _left: self._end_session(),
            lambda _error: self._end_session(),
        )

    def _end_session(self) -> None:
        self.leaving.value = False
        IAuthService.instance().logout()
        IPartyService.reset()
        if self.navigation_manager is not None:
            from ocd_app.views.LoginView import LoginView

            self.navigation_manager.goto(LoginView)

    def _invite_popup(self, invite: PartyInvite | None) -> InvitePopupViewModel | None:
        if invite is None:
            return None
        return InvitePopupViewModel(invite, self.party_service, on_accepted=self._on_invite_accepted)

    def _on_invite_accepted(self) -> None:
        """The invite is no longer waiting (the popup closes): the menu waits while the lobby can't be reached."""
        self.joining.value = not self.party_service.connected.value

    # --- the lobby ------------------------------------------------------------------

    def _on_connected(self, connected: bool) -> None:
        if connected:
            self.joining.value = False

    def _follow_partner(self, party: dict[str, Any]) -> None:
        """Keep the partner of the session as the lobby describes the party."""
        me = self.session.player
        partners = [member for member in party.get("members", []) if member != me]
        self.session.partner = partners[0] if partners else None
        self.refresh_profiles()

    def _on_party(self, party: dict[str, Any]) -> None:
        """
        The party changed: show the partner, and follow the leader into a game. The guest goes to
        the New Game screen as soon as the leader opens it; for a loaded game, they stay in the
        menu and join the game once the leader has loaded it.
        """
        self._follow_partner(party)
        if self.join_loaded_game():
            return
        if (
            self.navigation_manager is not None
            and party.get("in_setup")
            and party.get("leader") != self.session.player
            and party.get("launch_mode") == "newGame"
        ):
            from ocd_app.views.NewGameView import NewGameView

            self.navigation_manager.goto(lambda screen, mgr: NewGameView(screen, mgr, player_count=2))

    def _on_game_ready(self, ready: dict[str, Any] | None) -> None:
        if ready:
            self.join_loaded_game()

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
        from ocd_app.view_models.RemoteGameLauncher import RemoteGameLauncher

        service = self.party_service
        ready = service.game_ready_event
        if not ready or not ready.get("save_data"):
            return False
        service.game_ready_event = None
        return RemoteGameLauncher.open_saved_game(self.navigation_manager, ready)
