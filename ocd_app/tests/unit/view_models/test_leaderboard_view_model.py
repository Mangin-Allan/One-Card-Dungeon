from datetime import UTC, datetime

from ocd_app.services.GameScore import GameScore
from ocd_app.view_models.LeaderboardViewModel import (
    LeaderboardAction,
    LeaderboardViewModel,
)
from fakes.FakeGameScoreService import FakeGameScoreService


def test_the_leaderboard_starts_empty() -> None:
    view_model = LeaderboardViewModel(FakeGameScoreService())

    assert view_model.entries == []
    assert view_model.empty_message == "NO SCORE YET"
    assert view_model.category_name == "SOLO - GLOBAL"


def test_back_asks_to_leave_the_screen() -> None:
    assert LeaderboardViewModel(FakeGameScoreService()).back() is LeaderboardAction.BACK


def test_the_leaderboard_loads_and_sorts_scores() -> None:
    service = FakeGameScoreService()
    service.scores = [
        GameScore(1, 100, datetime(2026, 11, 20, tzinfo=UTC), 1, None),
        GameScore(2, 900, datetime(2026, 11, 20, tzinfo=UTC), 2, None),
    ]

    view_model = LeaderboardViewModel(service)

    assert view_model.entries == ["1. 900  P1:2", "2. 100  P1:1"]


def test_category_navigation_loads_a_new_leaderboard() -> None:
    service = FakeGameScoreService()
    service.scores = [
        GameScore(1, 100, datetime(2026, 11, 20, tzinfo=UTC), 1, None),
        GameScore(2, 900, datetime(2026, 11, 20, tzinfo=UTC), 1, 2),
    ]

    view_model = LeaderboardViewModel(service)
    view_model.next_category()

    assert view_model.category_name == "SOLO - MY GAMES"
    view_model.select_category(2)
    assert view_model.category_name == "MULTIPLAYER - GLOBAL"
