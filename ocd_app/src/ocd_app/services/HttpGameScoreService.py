"""Read game scores from the REST API."""

from datetime import datetime
from typing import cast
from urllib.parse import quote

from ocd_app.services.ApiClient import ApiClient
from ocd_app.services.GameScore import GameScore
from ocd_app.services.IGameScoreService import (
    GameMode,
    IGameScoreService,
    LeaderboardScope,
)
from ocd_app.services.Session import Session


class HttpGameScoreService(IGameScoreService):
    """Read leaderboard entries under /game-scores using the session token."""

    MAX_SCORES: int = 100

    def __init__(self, session: Session, client: ApiClient | None = None) -> None:
        self.session = session
        self.client = ApiClient() if client is None else client

    def list_scores(self, mode: GameMode, scope: LeaderboardScope) -> list[GameScore]:
        """Fetch, filter and rank scores for one of the four leaderboards."""
        if self.session.token is None:
            return []

        filters: dict[str, object] | None = None
        if mode is GameMode.SOLO:
            solo_filter: dict[str, object] = {"field": "player2", "value": "null"}
            if scope is LeaderboardScope.PARTICIPATING:
                player_id = self._player_id()
                if player_id is None:
                    return []
                filters = {
                    "operator": "AND",
                    "conditions": [
                        solo_filter,
                        {
                            "operator": "OR",
                            "conditions": [
                                {"field": "player1", "value": str(player_id)},
                                {"field": "player2", "value": str(player_id)},
                            ],
                        },
                    ],
                }
            else:
                filters = solo_filter
        elif scope is LeaderboardScope.PARTICIPATING:
            player_id = self._player_id()
            if player_id is None:
                return []
            filters = {
                "operator": "OR",
                "conditions": [
                    {"field": "player1", "value": str(player_id)},
                    {"field": "player2", "value": str(player_id)},
                ],
            }

        body: dict[str, object] = {
            "order": {"score": "DEC"},
            "count": self.MAX_SCORES,
        }
        if filters is not None:
            body["filters"] = filters

        status, response = self.client.request(
            "POST",
            "/game-scores/search",
            body,
            self.session.token,
        )
        if status != 200:
            return []

        if not isinstance(response, dict):
            return []
        response_data = cast(dict[str, object], response)
        raw_scores = response_data.get("data")
        if not isinstance(raw_scores, list):
            return []
        score_rows = cast(list[object], raw_scores)

        scores: list[GameScore] = []
        for raw_row in score_rows:
            if not isinstance(raw_row, dict):
                continue
            row = cast(dict[str, object], raw_row)
            scores.append(
                GameScore(
                    id=int(str(row["id"])),
                    score=int(str(row["score"])),
                    date=datetime.fromisoformat(str(row["date"])),
                    player1=int(str(row["player1"])),
                    player2=None if row["player2"] is None else int(str(row["player2"])),
                )
            )

        if mode is GameMode.SOLO:
            scores = [score for score in scores if score.player2 is None]
        else:
            scores = [score for score in scores if score.player2 is not None]

        if scope is LeaderboardScope.PARTICIPATING:
            player_id = self._player_id()
            if player_id is None:
                return []
            scores = [
                score
                for score in scores
                if score.player1 == player_id or score.player2 == player_id
            ]

        return sorted(scores, key=lambda score: score.score, reverse=True)

    def _player_id(self) -> int | None:
        if self.session.player is None:
            return None
        status, body = self.client.request(
            "GET",
            f"/players/?username={quote(self.session.player)}",
            token=self.session.token,
        )
        if status != 200:
            return None
        return int(body["id"])
