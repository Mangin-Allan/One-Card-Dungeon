from unittest.mock import Mock

from fakes.GameScenes import (
    build_game,
    build_game_manager,
    build_multiplayer_game_manager,
)
from ocd_app.view_models.game.model.WaitingButtonStatus import WaitingButtonStatus
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice


def test_the_screen_shows_the_game_as_it_is_when_it_opens() -> None:
    _, vm = build_game(StateRollDice)
    screen = vm.screen

    assert screen.monster_info.value.name == "Goblin"
    assert screen.player_info.value.name == "testplayer"
    assert screen.partner_info.value is None
    assert screen.board_info.value.level == 0
    assert screen.controls.value.can_roll_dice
    assert not screen.syncing.value


def test_a_refresh_publishes_the_game_as_it_is_now() -> None:
    gm, vm = build_game(StateRollDice)
    screen = vm.screen

    gm.set_state(StatePlayer)
    assert screen.controls.value.can_roll_dice  # not published yet
    screen.refresh()

    assert not screen.controls.value.can_roll_dice
    assert screen.controls.value.can_end_turn
    assert screen.board_info.value.move_zone == vm.info.move_zone


def test_the_entities_of_the_map_are_published_once_they_move() -> None:
    _, vm = build_game(StatePlayer)
    before = vm.screen.board_info.value

    vm.turn.move_player(1, 0)
    vm.screen.refresh()

    assert vm.screen.board_info.value.entities != before.entities


def test_the_dice_are_placed_during_the_assignment_only() -> None:
    gm, vm = build_game(StateAssignDice)
    screen = vm.screen
    assert screen.dice.assignment is not None
    assert screen.can_place_dice.value

    gm.set_state(StatePlayer)
    screen.refresh()

    assert screen.dice.assignment is None
    assert not screen.can_place_dice.value


def test_the_dice_just_rolled_are_shown_rolling() -> None:
    gm, vm = build_game(StateAssignDice)
    gm.map.players[0].dices = (4, 2, 6)

    vm.screen.roll_on_screen()

    assert vm.screen.dice.rolling.value
    assert vm.screen.last_rolled_dice == (4, 2, 6)
    assert not vm.screen.can_place_dice.value  # not while they roll


def test_nothing_can_be_played_while_the_end_of_the_game_is_open() -> None:
    vm = GameViewModel(build_game_manager(), Mock(), navigation_manager=Mock())

    vm.popups.open_game_over()
    vm.screen.refresh()

    controls = vm.screen.controls.value
    assert not controls.can_roll_dice
    assert not controls.can_save


def test_the_buttons_wait_for_the_monsters_once_the_turn_is_ended_in_multiplayer() -> None:
    gm = build_multiplayer_game_manager(StatePlayer)
    gm.index = 0
    vm = GameViewModel(gm)

    vm.screen.monster_turn = True
    vm.screen.refresh()

    assert vm.screen.controls.value.waiting is WaitingButtonStatus.MONSTER_TURN
    assert not vm.screen.controls.value.can_end_turn


def test_a_multiplayer_screen_waits_for_the_first_state_of_the_server() -> None:
    gm = build_multiplayer_game_manager()
    gm.synced = False

    vm = GameViewModel(gm)

    assert vm.screen.syncing.value
    assert vm.screen.partner_info.value is not None
