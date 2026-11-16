from unittest.mock import MagicMock

from ocd_app.view_models.PauseMenuViewModel import PauseMenuViewModel
from ocd_app.views.HomeView import HomeView


def build_view_model() -> tuple[PauseMenuViewModel, MagicMock, MagicMock, MagicMock]:
    navigation = MagicMock()
    on_save = MagicMock()
    resume_view = MagicMock()
    return PauseMenuViewModel(navigation, on_save, resume_view), navigation, on_save, resume_view


def test_popup_offers_resume_save_and_exit_then_exit() -> None:
    view_model, _, _, _ = build_view_model()

    assert [(b.action, b.label) for b in view_model.buttons] == [
        ("resume", "Resume"),
        ("save_and_exit", "Save and exit"),
        ("exit", "Exit"),
    ]
    assert [b.primary for b in view_model.buttons] == [True, False, False]


def test_resume_goes_back_to_the_game_without_saving() -> None:
    view_model, navigation, on_save, resume_view = build_view_model()

    view_model.resume()

    navigation.goto.assert_called_once_with(resume_view)
    on_save.assert_not_called()


def test_save_and_exit_saves_then_goes_to_the_main_menu() -> None:
    view_model, navigation, on_save, _ = build_view_model()

    view_model.save_and_exit()

    on_save.assert_called_once_with()
    navigation.goto.assert_called_once_with(HomeView)


def test_exit_goes_to_the_main_menu_without_saving() -> None:
    view_model, navigation, on_save, _ = build_view_model()

    view_model.exit()

    on_save.assert_not_called()
    navigation.goto.assert_called_once_with(HomeView)
