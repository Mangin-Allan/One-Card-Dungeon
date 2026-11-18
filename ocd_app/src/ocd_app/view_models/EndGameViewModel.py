"""The content of the popup shown at the end of the game, independent from pygame."""

from ocd_app.view_models.ButtonModel import ButtonModel


class EndGameViewModel:
    """
    The content of the popup shown when the game ends (victory or defeat).

    Attributes:
        won (bool): If the game is won.
        level (int): The index (starting at 0) of the level where the game ended.

    Methods:
        header(self) -> str:
            The small header of the popup.
        title(self) -> str:
            The big title of the popup.
        subtitle(self) -> str:
            The line that sums up the game.
        buttons(self) -> list[ButtonModel]:
            The buttons of the popup, the first one is the primary action.
    """

    def __init__(self, won: bool, level: int) -> None:
        """
        Create the content of the popup.

        Args:
            won (bool): If the game is won.
            level (int): The index (starting at 0) of the level where the game ended.
        """
        self.won: bool = won
        self.level: int = level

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
