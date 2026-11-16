"""The state of the leaderboard screen, without pygame."""

from enum import Enum


class LeaderboardAction(Enum):
    """What the view has to do after an action of the view model."""

    NONE = "none"
    BACK = "back"


class LeaderboardViewModel:
    """
    The state of the leaderboard screen.

    There is no database yet: the leaderboard is always empty. The scores will be
    read here once they are stored, the view only shows what this class gives.

    Attributes:
        entries (list[str]): The rows of the leaderboard, best score first. Empty for now.

    Methods:
        empty_message(self) -> str:
            The text shown when there is no score.
        back(self) -> LeaderboardAction:
            Ask to leave the screen.
    """

    def __init__(self) -> None:
        """Create the state of the screen, with no score."""
        self.entries: list[str] = []

    @property
    def empty_message(self) -> str:
        """
        Returns:
            str: The text shown when there is no score.
        """
        return "NO SCORE YET"

    def back(self) -> LeaderboardAction:
        """
        Ask to leave the screen.

        Returns:
            LeaderboardAction: BACK, the view does the navigation.
        """
        return LeaderboardAction.BACK
