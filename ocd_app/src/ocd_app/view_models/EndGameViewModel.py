"""The content of the popup shown at the end of the game, independent from pygame."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ocd_app.shared.Tasks import Tasks
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateWin import StateWin

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager
    from ocd_app.shared.IGameManagerService import IGameManagerService


class EndGameViewModel:
    """
    The content of the popup shown over the game screen when the game ends (victory or defeat).

    Attributes:
        won (bool): If the game is won.
        level (int): The index (starting at 0) of the level where the game ended.
        navigation_manager (NavigationManager | None): Used to leave the popup (None in some tests).
        game_manager (IGameManagerService | None): The game that ended. In online multiplayer,
            player 1 chooses for both: a new game (both players go back to the New Game screen) or
            the menu (leaving the game sends player 2 to the menu too); player 2 waits, or leaves
            the party. A game with a bot partner is chosen for like a solo game.
        tasks (Tasks): The updates of the game server followed while the popup is shown (cancelled
            when the popup leaves the screen, or with the game screen).
        waits_for_player_one (bool): Whether this player waits for the choice of player 1 (the
            buttons are then hidden).

    Methods:
        replay(self) -> None:
            Play again.
        menu(self) -> None:
            Go back to the main menu.
        leave_party(self) -> None:
            Player 2 stops waiting: leave the party and go back to the main menu.
        on_network_update(self) -> None:
            Follow the choice of player 1 sent by the server: the menu, or the game again.
    """

    def __init__(
        self,
        won: bool,
        level: int,
        navigation_manager: NavigationManager | None = None,
        game_manager: IGameManagerService | None = None,
        tasks: Tasks | None = None,
    ) -> None:
        """
        Create the content of the popup.

        Args:
            won (bool): If the game is won.
            level (int): The index (starting at 0) of the level where the game ended.
            navigation_manager (NavigationManager | None): Used to leave the popup.
            game_manager (IGameManagerService | None): The game that ended (needed in multiplayer).
            tasks (Tasks | None): The group of the popup, made by the game screen with
                ``tasks.child()`` (a group of its own if not given).
        """
        self.won: bool = won
        self.level: int = level
        self.navigation_manager = navigation_manager
        self.game_manager = game_manager
        self.tasks = Tasks() if tasks is None else tasks
        self.waits_for_player_one: bool = (
            game_manager is not None and self._is_online and game_manager.player_index != 0
        )
        if game_manager is not None and self._is_online:
            # Called by the thread of the connection: the update is applied at the next frame,
            # unless the popup is closed meanwhile.
            game_manager.set_on_state_updated(lambda: self.tasks.later(self.on_network_update))

    @property
    def _is_online(self) -> bool:
        """Whether player 2 is someone else: a game with a bot partner is played on this computer."""
        gm = self.game_manager
        return gm is not None and gm.is_multiplayer and not gm.has_partner_bot

    def on_network_update(self) -> None:
        """
        Follow the choice of player 1 (multiplayer): back to the menu once player 1 has left the
        game, or the game screen once the server has started the game again.
        """
        gm = self.game_manager
        if gm is None or self.navigation_manager is None or not self._is_online:
            return
        if gm.has_ended:
            if gm.auto_save is not None:
                gm.auto_save.stop()
            gm.leave()
            from ocd_app.shared.IPartyService import IPartyService

            party = IPartyService.instance().party
            if party.get("in_setup") and party.get("launch_mode") == "newGame":
                from ocd_app.views.NewGameView import NewGameView

                self.navigation_manager.goto(
                    lambda screen, manager: NewGameView(screen, manager, player_count=2)
                )
                return
            from ocd_app.views.HomeView import HomeView

            self.navigation_manager.goto(HomeView)
            return
        gm.consume_dirty()
        if isinstance(gm.state(), (StateGameOver, StateWin)):
            return
        gm.auto_save = None  # a new game: a new crash copy, created by the game screen
        from ocd_app.views.GameView import GameView

        self.navigation_manager.goto(lambda screen, manager: GameView(screen, manager, gm))

    def replay(self) -> None:
        """
        Play again: the New Game screen, to start a new game. In online multiplayer, player 1 starts
        a new shared setup and player 2 joins it from the party update.
        """
        if self.waits_for_player_one:
            return
        online = self._is_online
        if online:
            from ocd_app.shared.IPartyService import IPartyService

            IPartyService.instance().set_launch_mode("newGame")
        self._leave_game()
        if self.navigation_manager is None:
            return
        # Imported here: the New Game screen leads to the game, which opens this popup.
        from ocd_app.views.NewGameView import NewGameView

        if online:
            self.navigation_manager.goto(lambda screen, manager: NewGameView(screen, manager, player_count=2))
        else:
            self.navigation_manager.goto(NewGameView)

    def menu(self) -> None:
        """Go back to the main menu. In multiplayer, player 1 leaves the game: player 2 goes back too."""
        if self.navigation_manager is None or self.waits_for_player_one:
            return
        self._leave_game()
        self._go_home()

    def leave_party(self) -> None:
        """Player 2 stops waiting for player 1: leave the party and the game, then the main menu."""
        if self.navigation_manager is None or not self.waits_for_player_one:
            return
        from ocd_app.shared.IPartyService import IPartyService

        IPartyService.instance().leave_party()
        self._leave_game()
        self._go_home()

    def _leave_game(self) -> None:
        """Leave a game of two players (the connection, or the computations of the bot partner)."""
        gm = self.game_manager
        if gm is None or not gm.is_multiplayer:
            return
        if gm.auto_save is not None:
            gm.auto_save.stop()
        gm.leave()

    def _go_home(self) -> None:
        if self.navigation_manager is None:
            return
        # Imported here: the home screen leads to the game, which opens this popup.
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)
