from unittest.mock import MagicMock

from ocd_app.view_models.PauseMenuViewModel import PauseMenuMessage, PauseMenuViewModel
from ocd_app.views.HomeView import HomeView


def build_view_model() -> tuple[PauseMenuViewModel, MagicMock, MagicMock, MagicMock]:
    navigation = MagicMock()
    on_save = MagicMock()
    on_resume = MagicMock()
    return PauseMenuViewModel(navigation, on_save, on_resume), navigation, on_save, on_resume


def test_resume_closes_the_menu_without_saving() -> None:
    view_model, navigation, on_save, on_resume = build_view_model()

    view_model.resume()

    on_resume.assert_called_once_with()
    navigation.goto.assert_not_called()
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


def test_exit_leaves_the_game() -> None:
    on_exit = MagicMock()
    view_model = PauseMenuViewModel(MagicMock(), MagicMock(), MagicMock(), on_exit=on_exit)

    view_model.exit()

    on_exit.assert_called_once_with()


def test_save_and_exit_saves_before_leaving_the_game() -> None:
    calls: list[str] = []

    def save() -> bool:
        calls.append("save")
        return True

    view_model = PauseMenuViewModel(MagicMock(), save, MagicMock(), on_exit=lambda: calls.append("leave"))

    view_model.save_and_exit()

    assert calls == ["save", "leave"]


def test_a_failed_save_keeps_the_game_open_and_says_it() -> None:
    navigation, on_exit = MagicMock(), MagicMock()
    view_model = PauseMenuViewModel(navigation, lambda: False, MagicMock(), on_exit=on_exit)

    view_model.save_and_exit()

    assert view_model.message.value is PauseMenuMessage.SAVE_FAILED
    on_exit.assert_not_called()
    navigation.goto.assert_not_called()


def test_saving_again_after_a_failure_leaves_the_game() -> None:
    results = iter([False, True])
    navigation = MagicMock()
    view_model = PauseMenuViewModel(navigation, lambda: next(results), MagicMock())

    view_model.save_and_exit()
    view_model.save_and_exit()

    assert view_model.message.value is PauseMenuMessage.NONE
    navigation.goto.assert_called_once_with(HomeView)


def test_a_game_left_by_the_other_player_goes_back_to_the_main_menu() -> None:
    navigation, on_resume, on_exit, on_ended = MagicMock(), MagicMock(), MagicMock(), MagicMock()
    view_model = PauseMenuViewModel(
        navigation, MagicMock(), on_resume, on_exit=on_exit, has_ended=lambda: True, on_ended=on_ended
    )

    view_model.resume()

    navigation.goto.assert_called_once_with(HomeView)
    on_resume.assert_not_called()
    # Cut by the other player, not left: the crash copy of the game is kept.
    on_ended.assert_called_once_with()
    on_exit.assert_not_called()


def test_a_game_still_played_is_not_left() -> None:
    navigation = MagicMock()
    view_model = PauseMenuViewModel(navigation, MagicMock(), MagicMock())

    assert view_model.leave_if_ended() is False
    navigation.goto.assert_not_called()
