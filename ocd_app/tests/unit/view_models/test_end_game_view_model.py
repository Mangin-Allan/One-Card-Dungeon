from unittest.mock import MagicMock

from ocd_app.view_models.ButtonModel import ButtonModel
from ocd_app.view_models.EndGameViewModel import EndGameViewModel
from ocd_app.views.HomeView import HomeView
from ocd_app.views.NewGameView import NewGameView
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateRollDice import StateRollDice


def test_victory_content() -> None:
    view_model: EndGameViewModel = EndGameViewModel(won=True, level=2)
    buttons: list[ButtonModel] = view_model.buttons
    assert view_model.title == "Victory"
    assert view_model.subtitle == "Dungeon cleared · 3 levels completed"
    assert len(buttons) == 2
    assert buttons[0].label == "Play again"
    assert buttons[0].primary
    assert not buttons[1].primary


def test_victory_on_first_level_is_singular() -> None:
    view_model: EndGameViewModel = EndGameViewModel(won=True, level=0)
    assert view_model.subtitle == "Dungeon cleared · 1 level completed"


def test_defeat_content() -> None:
    view_model: EndGameViewModel = EndGameViewModel(won=False, level=0)
    buttons: list[ButtonModel] = view_model.buttons
    assert view_model.title == "Defeat"
    assert view_model.subtitle == "Died on level 1"
    assert buttons[0].label == "Try again"


def test_only_one_primary_button() -> None:
    view_model: EndGameViewModel = EndGameViewModel(won=False, level=0)
    primary_count: int = 0
    button: ButtonModel
    for button in view_model.buttons:
        if button.primary:
            primary_count = primary_count + 1
    assert primary_count == 1


# --- navigation ---------------------------------------------------------------


def test_main_menu_goes_to_the_home_screen() -> None:
    navigation = MagicMock()

    EndGameViewModel(won=False, level=0, navigation_manager=navigation).menu()

    navigation.goto.assert_called_once_with(HomeView)


def test_try_again_starts_a_new_game() -> None:
    navigation = MagicMock()

    EndGameViewModel(won=False, level=0, navigation_manager=navigation).replay()

    navigation.goto.assert_called_once_with(NewGameView)


def test_the_buttons_do_nothing_without_navigation() -> None:
    view_model = EndGameViewModel(won=False, level=0)

    view_model.replay()  # no error
    view_model.menu()


# --- multiplayer: player 1 chooses for both -----------------------------------------------------


def _multiplayer_game(player_index: int, state: object | None = None) -> MagicMock:
    game_manager = MagicMock()
    game_manager.is_multiplayer = True
    game_manager.player_index = player_index
    game_manager.has_ended = False
    game_manager.state.return_value = StateGameOver.__new__(StateGameOver) if state is None else state
    return game_manager


def test_player_1_restarts_the_same_game_for_both() -> None:
    navigation = MagicMock()
    game_manager = _multiplayer_game(0)
    view_model = EndGameViewModel(won=False, level=3, navigation_manager=navigation, game_manager=game_manager)

    view_model.replay()

    game_manager.restart.assert_called_once_with()
    navigation.goto.assert_not_called()  # the new game comes from the server
    assert view_model.waiting_text == "Restarting..."


def test_player_1_going_to_the_menu_leaves_the_game_for_both() -> None:
    navigation = MagicMock()
    game_manager = _multiplayer_game(0)

    EndGameViewModel(won=True, level=3, navigation_manager=navigation, game_manager=game_manager).menu()

    game_manager.leave.assert_called_once_with()
    navigation.goto.assert_called_once_with(HomeView)


def test_player_2_waits_for_the_choice_of_player_1() -> None:
    navigation = MagicMock()
    game_manager = _multiplayer_game(1)
    view_model = EndGameViewModel(won=False, level=0, navigation_manager=navigation, game_manager=game_manager)

    assert view_model.buttons == []
    assert view_model.waiting_text is not None
    view_model.replay()
    view_model.menu()

    game_manager.restart.assert_not_called()
    game_manager.leave.assert_not_called()
    navigation.goto.assert_not_called()


def test_player_2_goes_back_to_the_menu_when_player_1_leaves() -> None:
    navigation = MagicMock()
    game_manager = _multiplayer_game(1)
    view_model = EndGameViewModel(won=False, level=0, navigation_manager=navigation, game_manager=game_manager)

    game_manager.has_ended = True
    view_model.on_network_update()

    navigation.goto.assert_called_once_with(HomeView)


def test_both_players_play_again_when_the_server_restarts_the_game() -> None:
    navigation = MagicMock()
    game_manager = _multiplayer_game(1)
    view_model = EndGameViewModel(won=False, level=0, navigation_manager=navigation, game_manager=game_manager)

    view_model.on_network_update()
    navigation.goto.assert_not_called()  # still over

    game_manager.state.return_value = StateRollDice.__new__(StateRollDice)
    game_manager.auto_save = MagicMock()
    view_model.on_network_update()

    assert navigation.goto.call_count == 1
    assert navigation.goto.call_args.args[0] not in (HomeView, NewGameView)  # the game screen
    assert game_manager.auto_save is None  # a new autosave for the new game
