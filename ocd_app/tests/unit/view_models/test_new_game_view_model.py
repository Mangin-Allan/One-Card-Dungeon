from pathlib import Path
from unittest.mock import MagicMock

import pytest
from ocd_app.view_models.BotDriver import BotDriver
from ocd_app.view_models.NewGameViewModel import Difficulty, NewGameViewModel
from ocd_app.views.HomeView import HomeView
from ocd_lib.ai.Genome import Genome
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.GameManager import GameManager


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


def test_the_bot_plays_solo_with_the_base_character_on_medium() -> None:
    vm = NewGameViewModel()
    vm.cycle_character(0, 2)
    vm.select_difficulty(Difficulty.HARD)

    vm.toggle_bot()

    config = vm.build_config()
    assert config.bot is True
    assert config.characters == ("PlayerBase",)
    assert config.difficulty is Difficulty.MEDIUM
    assert vm.player_label == "Player : AI"


def test_the_choices_of_the_bot_can_not_be_changed() -> None:
    vm = NewGameViewModel()
    vm.toggle_bot()

    vm.cycle_character(0, 1)
    vm.select_difficulty(Difficulty.PERSONALIZED)

    assert vm.characters == ("PlayerBase",)
    assert vm.difficulty is Difficulty.MEDIUM


def test_the_bot_can_not_play_a_coop_game() -> None:
    vm = NewGameViewModel(player_count=2)

    vm.toggle_bot()

    assert vm.can_choose_bot is False
    assert vm.bot is False


def test_the_player_plays_again_once_the_bot_is_unselected() -> None:
    vm = NewGameViewModel()
    vm.toggle_bot()
    vm.toggle_bot()

    assert vm.build_config().bot is False
    assert vm.player_label == "Player : Human"


def test_a_bot_drives_only_the_games_it_plays() -> None:
    game = MagicMock(spec=GameManager)
    game.board = MagicMock(players=[PlayerFactory.create_default("Barbarian")])
    vm = NewGameViewModel()
    assert vm.build_bot_driver(game) is None

    vm.toggle_bot()
    driver = vm.build_bot_driver(game)

    assert isinstance(driver, BotDriver)
    assert driver.game is game
    # Le bot joue avec le génome entraîné pour la classe du joueur
    assert driver.bot.planner.genome == Genome.for_player("Barbarian")

