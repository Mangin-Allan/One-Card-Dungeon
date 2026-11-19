"""The content of the popup shown at the end of the game, independent from pygame."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ocd_app.view_models.ButtonModel import ButtonModel

if TYPE_CHECKING:
    from ocd_app.managers.NavigationManager import NavigationManager


class EndGameViewModel:
    """
    The content of the popup shown when the game ends (victory or defeat).

    Attributes:
        won (bool): If the game is won.
        level (int): The index (starting at 0) of the level where the game ended.
        navigation_manager (NavigationManager | None): Used to leave the popup (None in some tests).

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
    """

    def __init__(
        self,
        won: bool,
        level: int,
        navigation_manager: NavigationManager | None = None,
    ) -> None:
        """
        Create the content of the popup.

        Args:
            won (bool): If the game is won.
            level (int): The index (starting at 0) of the level where the game ended.
            navigation_manager (NavigationManager | None): Used to leave the popup.
        """
        self.won: bool = won
        self.level: int = level
        self.navigation_manager = navigation_manager

    def replay(self) -> None:
        """Play again: the New Game screen, to start a new game."""
        if self.navigation_manager is None:
            return
        # Imported here: the New Game screen leads to the game, which opens this popup.
        from ocd_app.views.NewGameView import NewGameView

        self.navigation_manager.goto(NewGameView)

    def menu(self) -> None:
        """Go back to the main menu."""
        if self.navigation_manager is None:
            return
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
            list[ButtonModel]: The replay button first, then the menu button.
        """
        replay_label: str = "Try again"
        if self.won:
            replay_label = "Play again"
        replay: ButtonModel = ButtonModel("replay", replay_label, True)
        menu: ButtonModel = ButtonModel("menu", "Main menu", False)
        return [replay, menu]
