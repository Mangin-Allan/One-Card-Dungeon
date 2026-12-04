"""The content of the popup shown at the end of the game, independent from pygame."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateWin import StateWin

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager
    from ocd_app.shared.IGameManagerService import IGameManagerService


class EndGameWaitingStatus(Enum):
    """Semantic state shown while this player waits for the other player."""

    RESTARTING = "restarting"
    WAITING_FOR_PLAYER_ONE = "waiting_for_player_one"


class EndGameViewModel:
    """
    The content of the popup shown when the game ends (victory or defeat).

    Attributes:
        won (bool): If the game is won.
        level (int): The index (starting at 0) of the level where the game ended.
        navigation_manager (NavigationManager | None): Used to leave the popup (None in some tests).
        game_manager (IGameManagerService | None): The game that ended. In multiplayer, player 1
            chooses for both: play the same game again (the server sends it to both) or go back to
            the menu (leaving the game sends player 2 to the menu too); player 2 waits.

    Methods:
        replay(self) -> None:
            Play again.
        menu(self) -> None:
            Go back to the main menu.
        waiting_status(self) -> EndGameWaitingStatus | None:
            Whether the player waits for player 1 or for the restarted game.
        on_network_update(self) -> None:
            Follow the choice of player 1 sent by the server: the menu, or the game again.
    """

    def __init__(
        self,
        won: bool,
        level: int,
        navigation_manager: NavigationManager | None = None,
        game_manager: IGameManagerService | None = None,
    ) -> None:
        """
        Create the content of the popup.

        Args:
            won (bool): If the game is won.
            level (int): The index (starting at 0) of the level where the game ended.
            navigation_manager (NavigationManager | None): Used to leave the popup.
            game_manager (IGameManagerService | None): The game that ended (needed in multiplayer).
        """
        self.won: bool = won
        self.level: int = level
        self.navigation_manager = navigation_manager
        self.game_manager = game_manager
        self._restarting = False

    @property
    def _is_multiplayer(self) -> bool:
        return self.game_manager is not None and self.game_manager.is_multiplayer

    @property
    def _chooses(self) -> bool:
        """Whether this player chooses what comes next: always in solo, player 1 in multiplayer."""
        return not self._is_multiplayer or (self.game_manager is not None and self.game_manager.player_index == 0)

    @property
    def waiting_status(self) -> EndGameWaitingStatus | None:
        if self._restarting:
            return EndGameWaitingStatus.RESTARTING
        if not self._chooses:
            return EndGameWaitingStatus.WAITING_FOR_PLAYER_ONE
        return None

    def on_network_update(self) -> None:
        """
        Follow the choice of player 1 (multiplayer): back to the menu once player 1 has left the
        game, or the game screen once the server has started the game again.
        """
        gm = self.game_manager
        if gm is None or self.navigation_manager is None or not gm.is_multiplayer:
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
        Play again: the New Game screen, to start a new game. In multiplayer, player 1 starts
        a new shared setup and player 2 joins it from the party update.
        """
        if self._is_multiplayer:
            if self._chooses and not self._restarting and self.game_manager is not None:
                self._restarting = True
                from ocd_app.shared.IPartyService import IPartyService

                IPartyService.instance().set_launch_mode("newGame")
                if self.game_manager.auto_save is not None:
                    self.game_manager.auto_save.stop()
                self.game_manager.leave()
                if self.navigation_manager is not None:
                    from ocd_app.views.NewGameView import NewGameView

                    self.navigation_manager.goto(
                        lambda screen, manager: NewGameView(screen, manager, player_count=2)
                    )
            return
        if self.navigation_manager is None:
            return
        # Imported here: the New Game screen leads to the game, which opens this popup.
        from ocd_app.views.NewGameView import NewGameView

        self.navigation_manager.goto(NewGameView)

    def menu(self) -> None:
        """Go back to the main menu. In multiplayer, player 1 leaves the game: player 2 goes back too."""
        if self.navigation_manager is None or not self._chooses:
            return
        if self._is_multiplayer and self.game_manager is not None:
            self.game_manager.leave()
        # Imported here: the home screen leads to the game, which opens this popup.
        from ocd_app.views.HomeView import HomeView

        self.navigation_manager.goto(HomeView)
