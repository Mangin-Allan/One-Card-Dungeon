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
    vm.difficulty.value = Difficulty.PERSONALIZED
    assert not vm.can_start.value
    with pytest.raises(ValueError):
        vm.build_config()
    vm.set_custom_file(Path("map.json"))
    assert vm.build_config().custom_file == Path("map.json")


def test_character_wraps() -> None:
    vm = NewGameViewModel()
    vm.choose_character(0, -1)
    assert vm.characters == ("Witch",)


def test_coop_each_player_picks_a_character() -> None:
    vm = NewGameViewModel(player_count=2)
    vm.character_indices.value = (1, 3)  # what the lobby says: each player chose their own character
    assert vm.build_config().characters == ("Barbarian", "Ranger")


def test_coop_a_player_only_chooses_their_own_character() -> None:
    vm = NewGameViewModel(player_count=2)
    vm.choose_character(1 - vm.my_slot.value, 1)
    assert vm.build_config().characters == ("PlayerBase", "PlayerBase")
    vm.choose_character(vm.my_slot.value, 1)
    assert vm.characters[vm.my_slot.value] == "Barbarian"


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


def test_the_bot_plays_with_the_chosen_character_and_difficulty() -> None:
    vm = NewGameViewModel()
    vm.choose_character(0, 1)
    vm.difficulty.value = Difficulty.HARD

    vm.toggle_bot()

    config = vm.build_config()
    assert config.bot is True
    assert config.characters == ("Barbarian",)
    assert config.difficulty is Difficulty.HARD
    assert vm.bot.value


def test_the_choices_can_still_be_changed_once_the_bot_plays() -> None:
    vm = NewGameViewModel()
    vm.toggle_bot()

    vm.choose_character(0, 4)
    vm.difficulty.value = Difficulty.EASY

    assert vm.characters == ("Witch",)
    assert vm.difficulty.value is Difficulty.EASY


def test_the_bot_can_not_play_a_coop_game() -> None:
    vm = NewGameViewModel(player_count=2)

    vm.toggle_bot()

    assert vm.can_choose_bot is False
    assert vm.bot.value is False


def test_the_player_plays_again_once_the_bot_is_unselected() -> None:
    vm = NewGameViewModel()
    vm.toggle_bot()
    vm.toggle_bot()

    assert vm.build_config().bot is False
    assert not vm.bot.value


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



def test_a_bot_partner_adds_a_second_player_on_the_two_player_maps() -> None:
    vm = NewGameViewModel()
    assert vm.map_folder == "onePlayer" and not vm.bot_partner.value

    vm.toggle_bot_partner()
    vm.choose_character(1, 4)

    config = vm.build_config()
    assert config.bot_partner is True
    assert config.characters == ("PlayerBase", "Witch")
    assert vm.map_folder == "twoPlayer"
    assert vm.bot_partner.value
    assert [player.name for player in vm.build_players()] == ["PlayerBase", "Witch"]


def test_the_bot_partner_plays_player_two_with_its_character() -> None:
    vm = NewGameViewModel()
    vm.toggle_bot_partner()
    vm.choose_character(1, 1)

    partner = vm.build_partner()

    assert partner.player == 1
    assert partner.planner.genome == Genome.for_duo_player("Barbarian", 1)


def test_with_a_bot_partner_the_two_bots_play_the_two_seats_of_the_duo_couple() -> None:
    game = MagicMock(spec=GameManager)
    game.board = MagicMock(players=[PlayerFactory.create_default("PlayerBase"), PlayerFactory.create_default("PlayerBase")])
    vm = NewGameViewModel()
    vm.toggle_bot()
    vm.toggle_bot_partner()

    driver = vm.build_bot_driver(game)

    assert driver is not None
    assert driver.bot.planner.genome == Genome.for_duo_player("PlayerBase", 0)  # l'ouvreur
    assert vm.build_partner().planner.genome == Genome.for_duo_player("PlayerBase", 1)  # le finisseur


def test_the_player_can_be_replaced_by_the_bot_next_to_the_bot_partner() -> None:
    vm = NewGameViewModel()
    vm.toggle_bot()
    vm.toggle_bot_partner()

    config = vm.build_config()

    assert config.bot and config.bot_partner
    assert len(config.characters) == 2


def test_an_online_coop_game_has_no_bot_partner() -> None:
    vm = NewGameViewModel(player_count=2)

    vm.toggle_bot_partner()

    assert vm.can_add_bot_partner is False and vm.bot_partner.value is False
