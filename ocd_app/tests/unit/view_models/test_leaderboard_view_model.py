from ocd_app.view_models.LeaderboardViewModel import (
    LeaderboardAction,
    LeaderboardViewModel,
)


def test_the_leaderboard_has_no_score_while_there_is_no_database() -> None:
    view_model = LeaderboardViewModel()

    assert view_model.entries == []
    assert view_model.empty_message == "NO SCORE YET"


def test_back_asks_to_leave_the_screen() -> None:
    assert LeaderboardViewModel().back() is LeaderboardAction.BACK
