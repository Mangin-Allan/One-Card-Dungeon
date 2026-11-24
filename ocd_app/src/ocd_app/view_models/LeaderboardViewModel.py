"""The state of the leaderboard screen, without pygame."""

from enum import Enum

from ocd_app.services.IGameScoreService import (
    GameMode,
    IGameScoreService,
    LeaderboardScope,
)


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

    CATEGORIES: tuple[tuple[str, GameMode, LeaderboardScope], ...] = (
        ("SOLO - GLOBAL", GameMode.SOLO, LeaderboardScope.GLOBAL),
        ("SOLO - MY GAMES", GameMode.SOLO, LeaderboardScope.PARTICIPATING),
        ("MULTIPLAYER - GLOBAL", GameMode.MULTIPLAYER, LeaderboardScope.GLOBAL),
        ("MULTIPLAYER - MY GAMES", GameMode.MULTIPLAYER, LeaderboardScope.PARTICIPATING),
    )

    def __init__(self, game_score_service: IGameScoreService | None = None) -> None:
        """Load the current category from the API or an injected service."""
        self.game_score_service = (
            IGameScoreService.instance()
            if game_score_service is None
            else game_score_service
        )
        self.category_index = 0
        self.entries: list[str] = []
        self.reload()

    @property
    def category_name(self) -> str:
        """Name of the leaderboard currently selected."""
        return self.CATEGORIES[self.category_index][0]

    def reload(self) -> None:
        """Refresh entries for the selected category."""
        _, mode, scope = self.CATEGORIES[self.category_index]
        scores = self.game_score_service.list_scores(mode, scope)
        self.entries = [
            f"{index}. {score.score}  P1:{score.player1}"
            + (f"  P2:{score.player2}" if score.player2 is not None else "")
            for index, score in enumerate(scores, start=1)
        ]

    def select_category(self, category_index: int) -> None:
        """Select a category by index and refresh it."""
        self.category_index = category_index % len(self.CATEGORIES)
        self.reload()

    def next_category(self) -> None:
        """Select the next leaderboard category."""
        self.select_category(self.category_index + 1)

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
