from datetime import datetime
from unittest.mock import MagicMock

from ocd_app.services.HttpGameScoreService import HttpGameScoreService
from ocd_app.services.IGameScoreService import GameMode, LeaderboardScope
from ocd_app.services.Session import Session


def make(rows: list[dict[str, object]], player_id: int | None = 1) -> HttpGameScoreService:
    client = MagicMock()
    def request(method: str, path: str, body: object = None, token: str | None = None) -> tuple[int, object]:
        del method, body, token
        if path.startswith("/players/"):
            return (404, None) if player_id is None else (200, {"id": player_id, "username": "alice"})
        return 200, {"data": rows, "page": 1, "total_page": 1}
    client.request.side_effect = request
    return HttpGameScoreService(
        Session(player="alice", token="token-alice"),
        client,
    )


def test_global_solo_scores_are_filtered_and_sorted() -> None:
    rows = [
        {"id": 1, "score": 100, "date": "2026-11-20T10:00:00+00:00", "player1": 1, "player2": None},
        {"id": 2, "score": 900, "date": "2026-11-20T10:00:00+00:00", "player1": 2, "player2": None},
        {"id": 3, "score": 1500, "date": "2026-11-20T10:00:00+00:00", "player1": 1, "player2": 2},
    ]

    service = make(rows)
    scores = service.list_scores(GameMode.SOLO, LeaderboardScope.GLOBAL)

    assert [score.score for score in scores] == [900, 100]
    assert isinstance(scores[0].date, datetime)
    call = service.client.request.call_args
    assert call.args[0:3] == ("POST", "/game-scores/search", {
        "filters": {"field": "player2", "value": "null"},
        "order": {"score": "DEC"},
        "count": service.MAX_SCORES,
    })


def test_participating_multiplayer_scores_use_the_authenticated_player() -> None:
    rows = [
        {"id": 1, "score": 100, "date": "2026-11-20T10:00:00+00:00", "player1": 2, "player2": 1},
        {"id": 2, "score": 900, "date": "2026-11-20T10:00:00+00:00", "player1": 2, "player2": 3},
    ]

    service = make(rows)
    scores = service.list_scores(GameMode.MULTIPLAYER, LeaderboardScope.PARTICIPATING)

    assert [score.id for score in scores] == [1]
    search_call = next(
        call
        for call in service.client.request.call_args_list
        if call.args[1] == "/game-scores/search"
    )
    body = search_call.args[2]
    assert body["filters"] == {
        "operator": "OR",
        "conditions": [
            {"field": "player1", "value": "1"},
            {"field": "player2", "value": "1"},
        ],
    }


def test_without_a_token_no_score_is_requested() -> None:
    client = MagicMock()
    service = HttpGameScoreService(Session(token=None), client)

    assert service.list_scores(GameMode.SOLO, LeaderboardScope.GLOBAL) == []
    client.request.assert_not_called()
