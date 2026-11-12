from ocd_app.view_models.ButtonModel import ButtonModel
from ocd_app.view_models.EndGameViewModel import EndGameViewModel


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
