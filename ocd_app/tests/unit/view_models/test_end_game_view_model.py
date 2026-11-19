from unittest.mock import MagicMock

from ocd_app.view_models.ButtonModel import ButtonModel
from ocd_app.view_models.EndGameViewModel import EndGameViewModel
from ocd_app.views.HomeView import HomeView
from ocd_app.views.NewGameView import NewGameView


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
