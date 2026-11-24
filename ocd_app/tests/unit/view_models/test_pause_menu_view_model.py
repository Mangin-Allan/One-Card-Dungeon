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

    assert view_model.message == "SAVE FAILED, TRY AGAIN"
    on_exit.assert_not_called()
    navigation.goto.assert_not_called()


def test_saving_again_after_a_failure_leaves_the_game() -> None:
    results = iter([False, True])
    navigation = MagicMock()
    view_model = PauseMenuViewModel(navigation, lambda: next(results), MagicMock())

    view_model.save_and_exit()
    view_model.save_and_exit()

    assert view_model.message == ""
    navigation.goto.assert_called_once_with(HomeView)


def test_a_game_left_by_the_other_player_goes_back_to_the_main_menu() -> None:
    navigation, on_exit, on_ended = MagicMock(), MagicMock(), MagicMock()
    view_model = PauseMenuViewModel(
        navigation, MagicMock(), MagicMock(), on_exit=on_exit, has_ended=lambda: True, on_ended=on_ended
    )

    view_model.resume()

    navigation.goto.assert_called_once_with(HomeView)
    # Cut by the other player, not left: the crash copy of the game is kept.
    on_ended.assert_called_once_with()
    on_exit.assert_not_called()


def test_a_game_still_played_is_not_left() -> None:
    navigation = MagicMock()
    view_model = PauseMenuViewModel(navigation, MagicMock(), MagicMock())

    assert view_model.leave_if_ended() is False
    navigation.goto.assert_not_called()
