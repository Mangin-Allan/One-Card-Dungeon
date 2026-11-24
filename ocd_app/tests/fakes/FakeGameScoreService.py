"""Fake game-score service for app tests."""

from ocd_app.services.GameScore import GameScore
from ocd_app.services.IGameScoreService import (
    GameMode,
    IGameScoreService,
    LeaderboardScope,
)


class FakeGameScoreService(IGameScoreService):
    """Keep leaderboard entries in memory."""

    def __init__(self) -> None:
        self.scores: list[GameScore] = []

    def list_scores(self, mode: GameMode, scope: LeaderboardScope) -> list[GameScore]:
        del scope
        if mode is GameMode.SOLO:
            scores = [score for score in self.scores if score.player2 is None]
        else:
            scores = [score for score in self.scores if score.player2 is not None]
        return sorted(scores, key=lambda score: score.score, reverse=True)
