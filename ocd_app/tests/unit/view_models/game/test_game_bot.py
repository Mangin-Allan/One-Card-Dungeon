from unittest.mock import Mock

import pytest
from fakes.FakeSaveService import FakeSaveService
from fakes.GameScenes import bot_game, build_game_manager, build_skill_scene
from ocd_app.view_models.BotSpeed import BotSpeed
from ocd_app.view_models.BotStep import BotStep
from ocd_app.view_models.BotStepKind import BotStepKind
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.state.StatePlayer import StatePlayer


def test_the_bots_wait_while_the_pause_menu_is_open(monkeypatch: pytest.MonkeyPatch) -> None:
    gm = build_game_manager()
    vm = GameViewModel(gm, navigation_manager=Mock())
    played = Mock()
    monkeypatch.setattr(gm, "play_partner_bot", played)

    vm.popups.open_pause_menu()
    vm.bot.on_bot_step()
    played.assert_not_called()

    vm.popups.pause_menu.value = None
    vm.bot.on_bot_step()
    played.assert_called_once_with()


def test_the_dice_of_the_bot_are_put_in_their_slots() -> None:
    vm = GameViewModel(build_game_manager(), save_service=FakeSaveService())

    assignment = vm.bot.dice_assignment_of(AssignDiceAction(0, 2, 0, 1))

    assert assignment.slots == {DiceSlot.MOVE: 2, DiceSlot.ATTACK: 0, DiceSlot.DEFENSE: 1}
    assert assignment.is_complete


def test_the_die_put_on_the_range_by_the_bot_ranger_goes_to_the_range_slot() -> None:
    _, vm, _ = build_skill_scene("Ranger")

    assignment = vm.bot.dice_assignment_of(AssignDiceAction(0, None, 1, 2), RangerAction(0, 0))

    assert assignment.slots == {DiceSlot.RANGE: 0, DiceSlot.ATTACK: 1, DiceSlot.DEFENSE: 2}
    assert assignment.is_complete


def test_a_move_of_the_bot_is_shown_like_a_click() -> None:
    gm = bot_game(StatePlayer)
    vm = GameViewModel(gm, Mock(), save_service=FakeSaveService())

    vm.bot.play_bot_step(BotStep(BotStepKind.MOVE, MoveAction(0, 1, 0)))

    assert vm.context.player.posx == 1
    assert vm.screen.board_info.value.entities[-1][1] == 1  # the player, last of the entities


def test_a_refused_move_of_the_bot_ends_its_turn() -> None:
    gm = bot_game(StatePlayer)
    vm = GameViewModel(gm, Mock(), save_service=FakeSaveService())

    vm.bot.play_bot_step(BotStep(BotStepKind.MOVE, MoveAction(0, 1, 1)))  # a wall

    gm.bot_driver.abandon_turn.assert_called_once_with()  # type: ignore[union-attr]


def test_the_bot_is_paused_and_sped_up_from_the_screen() -> None:
    gm = bot_game()
    driver = gm.bot_driver
    assert driver is not None
    driver.toggle_pause.side_effect = lambda: setattr(driver, "paused", True)  # type: ignore[attr-defined]
    driver.toggle_speed.side_effect = lambda: setattr(driver, "speed", BotSpeed.FAST)  # type: ignore[attr-defined]
    bot = GameViewModel(gm, save_service=FakeSaveService()).bot
    assert bot.bot_delay.value == BotSpeed.NORMAL.delay_ms

    bot.toggle_bot_pause()
    bot.toggle_bot_speed()

    assert bot.bot_paused.value is True
    assert bot.bot_delay.value == BotSpeed.FAST.delay_ms


def test_leaving_the_bot_stops_its_clock_and_goes_back_to_the_main_menu() -> None:
    from ocd_app.views.HomeView import HomeView

    gm = bot_game()
    navigation = Mock()
    bot = GameViewModel(gm, save_service=FakeSaveService(), navigation_manager=navigation).bot

    bot.leave_bot_game()

    gm.bot_driver.cancel.assert_called_once_with()  # type: ignore[union-attr]
    assert gm.left
    assert bot.bot_delay.value == 0
    navigation.goto.assert_called_once_with(HomeView)


def test_a_game_without_bot_has_no_clock() -> None:
    assert GameViewModel(build_game_manager()).bot.bot_delay.value == 0
