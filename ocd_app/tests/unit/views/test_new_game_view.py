from unittest.mock import MagicMock, patch

from ocd_app.view_models.NewGameViewModel import Difficulty, NewGameViewModel
from ocd_app.views.NewGameView import NewGameView


def test_multiplayer_guest_builds_personalized_board_from_ready_event() -> None:
    view = NewGameView.__new__(NewGameView)
    view.view_model = NewGameViewModel(player_count=2)
    view.view_model.select_difficulty(Difficulty.PERSONALIZED)
    view.navigation_manager = MagicMock()
    custom_map_data = {"grids": [{"tiles": [], "monster": {}}]}
    grids = [MagicMock()]
    board = MagicMock()

    with (
        patch("ocd_app.views.NewGameView.GridLoader.load_data", return_value=grids) as load_data,
        patch("ocd_app.views.NewGameView.Board", return_value=board) as board_factory,
        patch("ocd_app.views.NewGameView.RemoteGameLauncher.open") as open_game,
    ):
        view._enter_multiplayer_game({"custom_map_data": custom_map_data})

    load_data.assert_called_once_with(custom_map_data)
    board_factory.assert_called_once_with(grids, view.view_model.build_players(), 0)
    board.createMap.assert_called_once_with(0)
    open_game.assert_called_once_with(view.navigation_manager, {"custom_map_data": custom_map_data}, board)
