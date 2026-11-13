import pytest

from ocd_app.view_models.HomeViewModel import HomeAction, HomeViewModel


def test_default_state() -> None:
    view_model = HomeViewModel()

    assert view_model.hovered_button == -1
    assert not view_model.profile_hovered
    assert view_model.message == ""
    assert view_model.MENU_ITEMS == (
        "NEW GAME",
        "LOAD GAME",
        "LEADERBOARD",
        "SETTING",
        "QUIT",
    )


def test_update_hover_stores_button_and_profile_state() -> None:
    view_model = HomeViewModel()

    view_model.update_hover(2, True)

    assert view_model.hovered_button == 2
    assert view_model.profile_hovered


def test_activate_profile_sets_message() -> None:
    view_model = HomeViewModel()

    view_model.activate_profile()

    assert view_model.message == "PROFILE - COMING SOON"


@pytest.mark.parametrize(
    ("index", "label"),
    [
        (0, "NEW GAME"),
        (1, "LOAD GAME"),
        (2, "LEADERBOARD"),
        (3, "SETTING"),
    ],
)
def test_activate_menu_button_sets_message(index: int, label: str) -> None:
    view_model = HomeViewModel()

    action = view_model.activate_button(index)

    assert action is HomeAction.NONE
    assert view_model.message == f"{label} - COMING SOON"


def test_activate_quit_returns_quit_action() -> None:
    view_model = HomeViewModel()

    action = view_model.activate_button(4)

    assert action is HomeAction.QUIT
    assert view_model.message == ""


@pytest.mark.parametrize("index", [-1, 5, 99])
def test_activate_invalid_button_does_nothing(index: int) -> None:
    view_model = HomeViewModel()

    action = view_model.activate_button(index)

    assert action is HomeAction.NONE
    assert view_model.message == ""
