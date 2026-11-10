from ocd_app.view_models.ButtonModel import ButtonModel
from ocd_app.view_models.EndGameViewModel import EndGameViewModel


def test_victory_content() -> None:
    view_model: EndGameViewModel = EndGameViewModel(won=True, level=2)
    buttons: list[ButtonModel] = view_model.buttons
    assert view_model.title == "Victoire"
    assert view_model.subtitle == "Donjon terminé · 3 niveaux franchis"
    assert len(buttons) == 2
    assert buttons[0].label == "Rejouer"
    assert buttons[0].variant == "primary"
    assert buttons[1].variant == "secondary"


def test_victory_on_first_level_is_singular() -> None:
    view_model: EndGameViewModel = EndGameViewModel(won=True, level=0)
    assert view_model.subtitle == "Donjon terminé · 1 niveau franchi"


def test_defeat_content() -> None:
    view_model: EndGameViewModel = EndGameViewModel(won=False, level=0)
    buttons: list[ButtonModel] = view_model.buttons
    assert view_model.title == "Défaite"
    assert view_model.subtitle == "Tombé au niveau 1"
    assert buttons[0].label == "Réessayer"


def test_only_one_primary_button() -> None:
    view_model: EndGameViewModel = EndGameViewModel(won=False, level=0)
    primary_count: int = 0
    button: ButtonModel
    for button in view_model.buttons:
        if button.variant == "primary":
            primary_count = primary_count + 1
    assert primary_count == 1
