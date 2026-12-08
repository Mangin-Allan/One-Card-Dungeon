"""State and menu actions of the Home screen, independent from pygame."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from ocd_app.managers.NavigationManager import NavigationManager
from ocd_app.services.Session import Session
from ocd_app.shared.IAuthService import IAuthService
from ocd_app.shared.IPartyService import IPartyService
from ocd_app.ui.Observable import Observable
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


@dataclass(frozen=True)
class PartyInvite:
    """
    An invite to join the party of another player, received from the lobby.

    Attributes:
        invite_id (str): The id of the invite, to answer it.
        sender (str): The pseudo of the player who invites.
    """

    invite_id: str
    sender: str


class HomeViewModel:
    """
    Own the home menu state without depending on pygame.

    ``poll`` (called at each frame) reads the lobby: the invites received, the answers to the
    profile popup, the partner who joined or left, and the game the leader opens.

    Attributes:
        navigation_manager (NavigationManager | None): Used to open the other screens (None in some tests).
        on_quit (Callable[[], None] | None): Closes the game (given by the view).
        session (Session): Who is logged in, and their partner in a party.
        message (Observable[HomeMessage]): The message shown in the footer.
        profiles (Observable[tuple[str, ...]]): The pseudos shown at the top: player 1, and player 2 in a party.
        leader (Observable[str | None]): The pseudo of the leader of the party, None alone.
        profile_popup (Observable[ProfilePopupViewModel | None]): The open profile popup.
        invite (Observable[PartyInvite | None]): The invite waiting for an answer.
        joining (Observable[bool]): Whether the player waits to join the party they accepted.

    Methods:
        menu_items (property) -> tuple[HomeMenuItem, ...]:
            The menu items in their display order.
        activate(self, item: HomeMenuItem) -> None:
            Run the action of a menu item.
        activate_profile(self) -> None:
            Open the profile popup.
        new_game, load_game, leaderboard, admin_users, setting, quit (self) -> None:
            The action of each menu item.
        accept_invite, decline_invite (self) -> None:
            Answer the invite received.
        logout(self) -> None:
            Leave the party and the session, then open the login screen.
        poll(self, dt_ms: int) -> None:
            Read the lobby, at each frame.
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
        self.invite: Observable[PartyInvite | None] = Observable(None)
        self.joining: Observable[bool] = Observable(False)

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
            self.party_service, self.session, on_closed=self._close_profile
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
        """Dissolve the party if needed, then return to login even if the server is unavailable."""
        auth = IAuthService.instance()
        if auth.session.partner is not None:
            self.party_service.leave_party_and_wait()
        auth.logout()
        IPartyService.reset()
        if self.navigation_manager is not None:
            from ocd_app.views.LoginView import LoginView

            self.navigation_manager.goto(LoginView)

    def accept_invite(self) -> None:
        """Join the party of the player who invited: the menu waits until the lobby is reached."""
        invite = self.invite.value
        if invite is None:
            return
        self.party_service.accept_invite(invite.invite_id)
        self.invite.value = None
        self.joining.value = True

    def decline_invite(self) -> None:
        """Refuse the invite received."""
        invite = self.invite.value
        if invite is None:
            return
        self.party_service.decline_invite(invite.invite_id)
        self.invite.value = None

    def poll(self, dt_ms: int = 16) -> None:
        """
        Read the lobby (called at each frame): the invites received, the answers to the profile
        popup, the partner, and the game the leader opens.

        Args:
            dt_ms (int): The time since the last frame, in milliseconds.
        """
        if not self.session.player:
            return
        service = self.party_service

        if self.joining.value:
            bridge = getattr(service, "bridge", None)
            if bridge is None or bridge.is_connected:
                self.joining.value = False
            return

        # 1. Réception d'une invitation chez le Joueur 2 -> ouvre la popup d'invitation
        pending = service.pending_invites
        if pending and self.invite.value is None and self.profile_popup.value is None:
            invite_data = pending.pop(0)
            self.invite.value = PartyInvite(str(invite_data["invite_id"]), str(invite_data["from"]))

        # 2. Suivi de la réponse chez le Joueur 1 -> met à jour ou ferme la popup de profil
        popup = self.profile_popup.value
        if popup is not None:
            popup.poll(dt_ms)

        # 3. Synchronise le partenaire dans Session dès que le groupe est mis à jour
        party = service.party
        me = self.session.player
        partners = [member for member in party.get("members", []) if member != me]
        self.session.partner = partners[0] if partners else None
        self.refresh_profiles()

        # 4. Téléporte l'invité sur l'écran de configuration dès que le chef ouvre New Game ;
        #    pour Load Game, l'invité reste au menu et rejoint la partie quand le chef l'a chargée.
        if self.join_loaded_game():
            return
        if (
            self.navigation_manager is not None
            and party.get("in_setup")
            and party.get("leader") != me
            and party.get("launch_mode") == "newGame"
        ):
            from ocd_app.views.NewGameView import NewGameView

            self.navigation_manager.goto(lambda screen, mgr: NewGameView(screen, mgr, player_count=2))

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
