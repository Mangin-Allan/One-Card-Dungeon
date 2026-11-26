"""The content of the popup shown at the end of the game, independent from pygame."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ocd_app.view_models.ButtonModel import ButtonModel
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateWin import StateWin

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager
    from ocd_app.shared.IGameManagerService import IGameManagerService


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
        header(self) -> str:
            The small header of the popup.
        title(self) -> str:
            The big title of the popup.
        subtitle(self) -> str:
            The line that sums up the game.
        buttons(self) -> list[ButtonModel]:
            The buttons of the popup, the first one is the primary action.
        replay(self) -> None:
            Play again.
        menu(self) -> None:
            Go back to the main menu.
        waiting_text(self) -> str | None:
            In multiplayer, what the player waits for (player 2, or player 1 once restarting).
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
    def waiting_text(self) -> str | None:
        """
        Returns:
            str | None: In multiplayer, what the player waits for; None when it can choose.
        """
        if self._restarting:
            return "Restarting..."
        if not self._chooses:
            return "Waiting for player 1..."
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
        the same game again for both players; the game screen opens when the server sends it.
        """
        if self._is_multiplayer:
            if self._chooses and not self._restarting and self.game_manager is not None:
                self._restarting = True
                self.game_manager.restart()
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

    @property
    def header(self) -> str:
        """
        Returns:
            str: The small header of the popup.
        """
        if self.won:
            return "END OF GAME / VICTORY"
        return "END OF GAME / DEFEAT"

    @property
    def title(self) -> str:
        """
        Returns:
            str: "Victory" or "Defeat".
        """
        if self.won:
            return "Victory"
        return "Defeat"

    @property
    def subtitle(self) -> str:
        """
        Returns:
            str: The number of levels cleared (victory) or the level where the player died (defeat).
        """
        level_number: int = self.level + 1
        if self.won:
            if level_number > 1:
                return f"Dungeon cleared · {level_number} levels completed"
            return "Dungeon cleared · 1 level completed"
        return f"Died on level {level_number}"

    @property
    def buttons(self) -> list[ButtonModel]:
        """
        One single primary action per view, short labels.

        Returns:
            list[ButtonModel]: The replay button first, then the menu button; none for the
                player who waits (player 2 in multiplayer, or once restarting).
        """
        if self.waiting_text is not None:
            return []
        replay_label: str = "Try again"
        if self.won:
            replay_label = "Play again"
        replay: ButtonModel = ButtonModel("replay", replay_label, True)
        menu: ButtonModel = ButtonModel("menu", "Main menu", False)
        return [replay, menu]
