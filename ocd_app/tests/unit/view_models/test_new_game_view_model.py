from pathlib import Path
from unittest.mock import MagicMock

import pytest
from ocd_app.view_models.NewGameViewModel import Difficulty, NewGameViewModel
from ocd_app.views.HomeView import HomeView


def test_default_is_valid_solo_easy() -> None:
    config = NewGameViewModel().build_config()
    assert config.characters == ("PlayerBase",)
    assert config.difficulty is Difficulty.EASY
    assert config.custom_file is None


def test_personalized_requires_file() -> None:
    vm = NewGameViewModel()
    vm.select_difficulty(Difficulty.PERSONALIZED)
    assert not vm.can_start
    with pytest.raises(ValueError):
        vm.build_config()
    vm.set_custom_file(Path("map.json"))
    assert vm.build_config().custom_file == Path("map.json")


def test_character_wraps() -> None:
    vm = NewGameViewModel()
    vm.cycle_character(0, -1)
    assert vm.characters == ("Witch",)


def test_coop_each_player_picks_a_character() -> None:
    vm = NewGameViewModel(player_count=2)
    vm.cycle_character(1, 3)
    vm.cycle_character(0, 1)
    assert vm.build_config().characters == ("Barbarian", "Ranger")


@pytest.mark.parametrize("count", [0, 3])
def test_invalid_player_count(count: int) -> None:
    with pytest.raises(ValueError):
        NewGameViewModel(player_count=count)


def test_back_goes_to_the_main_menu() -> None:
    navigation = MagicMock()

    NewGameViewModel(navigation_manager=navigation).back()

    navigation.goto.assert_called_once_with(HomeView)


def test_back_without_navigation_does_nothing() -> None:
    NewGameViewModel().back()  # no error
