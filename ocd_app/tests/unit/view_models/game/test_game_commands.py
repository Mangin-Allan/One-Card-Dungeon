from unittest.mock import Mock

import pytest
from fakes.GameScenes import (
    build_game,
    build_game_manager,
    build_multiplayer_game_manager,
)
from ocd_app.view_models.game.model.WaitingButtonStatus import WaitingButtonStatus
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice


def test_the_roll_button_rolls_the_dice_on_the_screen() -> None:
    gm = build_game_manager()
    gm.on_next = lambda: gm.set_state(StateAssignDice)
    vm = GameViewModel(gm, Mock())

    vm.commands.roll()

    assert vm.screen.dice.rolling.value
    assert vm.screen.controls.value.assigning


def test_a_dead_solo_player_opens_the_game_over_instead_of_rolling() -> None:
    gm = build_game_manager()
    gm.set_state(StateMonster)
    gm.map.players[0].hp = 0
    vm = GameViewModel(gm, Mock(), navigation_manager=Mock())

    vm.commands.roll()

    end = vm.popups.end_game.value
    assert end is not None and not end.won
    assert not vm.screen.controls.value.can_roll_dice


def test_the_assign_button_gives_the_placed_dice_to_the_stats() -> None:
    gm, vm = build_game(StateAssignDice)
    gm.on_next = lambda: gm.set_state(StatePlayer)
    vm.commands.validate_dice()  # nothing placed yet
    assert gm.executed == []

    for die in range(3):
        vm.screen.dice.click(die)
    vm.commands.validate_dice()

    assert vm.screen.dice.assignment is None
    assert vm.screen.controls.value.can_end_turn


def test_the_end_of_the_level_opens_once_the_monsters_have_played() -> None:
    gm, vm = build_game(StatePlayer)
    gm.on_next = lambda: gm.set_state(StateEndLvl)

    vm.commands.finish_turn()

    assert vm.popups.end_level.value is not None
    assert not vm.screen.controls.value.can_roll_dice


def test_the_end_turn_waits_for_the_server_in_multiplayer() -> None:
    gm = build_multiplayer_game_manager(StatePlayer)
    gm.index = 0
    vm = GameViewModel(gm)

    vm.commands.finish_turn()
    assert vm.screen.controls.value.waiting is WaitingButtonStatus.MONSTER_TURN

    vm.commands.on_network_update()  # the answer of the server
    assert vm.screen.controls.value.waiting is not WaitingButtonStatus.MONSTER_TURN


def test_a_click_on_a_tile_shows_the_move() -> None:
    _, vm = build_game(StatePlayer)
    before = vm.screen.board_info.value

    vm.commands.click_tile(1, 0)

    assert vm.context.player.posx == 1
    assert vm.screen.board_info.value.entities != before.entities


def test_undo_publishes_the_game_once_the_action_is_cancelled() -> None:
    gm, vm = build_game(StatePlayer)
    gm.on_reverse = lambda: gm.set_state(StateRollDice)

    vm.commands.undo()

    assert gm.reverse_calls == 1
    assert vm.screen.controls.value.can_roll_dice


def test_the_first_state_of_the_server_ends_the_waiting() -> None:
    gm = build_multiplayer_game_manager()
    gm.synced = False
    vm = GameViewModel(gm)

    vm.commands.on_network_update()

    assert not vm.screen.syncing.value


def test_the_new_dice_sent_by_the_server_roll_on_the_screen(monkeypatch: pytest.MonkeyPatch) -> None:
    gm = build_multiplayer_game_manager(StateAssignDice)
    vm = GameViewModel(gm)
    gm.map.players[1].dices = (4, 2, 6)
    monkeypatch.setattr(gm, "consume_dirty", lambda: True)

    vm.commands.on_network_update()

    assert vm.screen.dice.rolling.value


def test_the_pause_menu_closes_when_the_end_of_the_level_opens(monkeypatch: pytest.MonkeyPatch) -> None:
    gm = build_game_manager()
    gm.multiplayer = True
    gm.set_state(StateRollDice)
    vm = GameViewModel(gm, Mock(), navigation_manager=Mock())
    vm.popups.open_pause_menu()
    assert vm.popups.pause_menu.value is not None

    gm.set_state(StateEndLvl)  # a state of the game server, received under the menu
    monkeypatch.setattr(gm, "consume_dirty", lambda: True)
    vm.commands.on_network_update()

    assert vm.popups.pause_menu.value is None
    assert vm.popups.end_level.value is not None


def test_the_game_goes_on_once_the_reward_is_chosen() -> None:
    gm = build_game_manager()
    gm.set_state(StateEndLvl)
    gm.on_next = lambda: gm.set_state(StateRollDice)
    vm = GameViewModel(gm, Mock(), navigation_manager=Mock())

    vm.popups.open_end_level()
    rewards = vm.popups.end_level.value
    assert rewards is not None
    rewards.choose_stat(0)

    assert vm.popups.end_level.value is None
    assert gm.next_calls == 1
    assert vm.screen.controls.value.can_roll_dice


def test_a_game_left_while_the_reward_is_chosen_goes_back_to_the_main_menu() -> None:
    from ocd_app.views.HomeView import HomeView

    gm = build_game_manager()
    gm.set_state(StateEndLvl)
    navigation = Mock()
    vm = GameViewModel(gm, Mock(), navigation_manager=navigation)
    vm.popups.open_end_level()
    rewards = vm.popups.end_level.value
    assert rewards is not None

    gm.ended = True  # the other player left meanwhile
    rewards.choose_stat(0)

    assert gm.left
    navigation.goto.assert_called_once_with(HomeView)
