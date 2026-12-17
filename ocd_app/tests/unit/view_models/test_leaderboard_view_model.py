from unittest.mock import Mock

from ocd_app.view_models.LeaderboardViewModel import LeaderboardViewModel
from ocd_app.views.HomeView import HomeView


def test_the_leaderboard_has_no_score_while_there_is_no_database() -> None:
    view_model = LeaderboardViewModel()

    assert view_model.entries.value == ()


def test_back_goes_back_to_the_main_menu() -> None:
    navigation = Mock()

    LeaderboardViewModel(navigation).back()

    navigation.goto.assert_called_once_with(HomeView)
