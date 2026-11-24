"""Read game scores for the leaderboard."""

from abc import ABC, abstractmethod
from enum import Enum
from typing import ClassVar

from ocd_app.services.GameScore import GameScore


class GameMode(Enum):
    """The kind of party represented by a score."""

    SOLO = "solo"
    MULTIPLAYER = "multiplayer"


class LeaderboardScope(Enum):
    """Whether a leaderboard is global or limited to the logged player."""

    GLOBAL = "global"
    PARTICIPATING = "participating"


class IGameScoreService(ABC):
    """The game-score API, shared by the leaderboard screen."""

    _instance: ClassVar["IGameScoreService | None"] = None

    @classmethod
    def instance(cls) -> "IGameScoreService":
        """Get the shared API-backed game-score service."""
        if IGameScoreService._instance is None:
            from ocd_app.services.HttpGameScoreService import HttpGameScoreService
            from ocd_app.services.IAuthService import IAuthService

            IGameScoreService._instance = HttpGameScoreService(IAuthService.instance().session)
        return IGameScoreService._instance

    @abstractmethod
    def list_scores(self, mode: GameMode, scope: LeaderboardScope) -> list[GameScore]:
        """Return the requested leaderboard, newest independent of ranking."""
