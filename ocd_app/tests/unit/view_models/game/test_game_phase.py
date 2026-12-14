import pytest
from fakes.FakeSaveService import FakeSaveService
from fakes.GameScenes import (
    bot_game,
    build_game,
    build_game_manager,
    build_multiplayer_game_manager,
    build_player_2_game_manager,
    game_with_a_bot_partner,
)
from ocd_app.view_models.BotDriver import BotDriver
from ocd_app.view_models.game.model.WaitingButtonStatus import WaitingButtonStatus
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from ocd_lib.state.StateWin import StateWin


def test_the_buttons_follow_the_states_of_the_turn() -> None:
    gm = build_game_manager()
    phase = GameViewModel(gm).phase

    gm.set_state(StateRollDice)
    assert phase.can_roll_dice
    assert not phase.is_assign_dice_phase
    assert not phase.can_end_turn

    gm.set_state(StateMonster)
    assert phase.can_roll_dice
    assert not phase.is_assign_dice_phase
    assert not phase.can_end_turn

    gm.set_state(StateAssignDice)
    assert not phase.can_roll_dice
    assert phase.is_assign_dice_phase
    assert not phase.can_end_turn

    gm.set_state(StatePlayer)
    assert not phase.can_roll_dice
    assert not phase.is_assign_dice_phase
    assert phase.can_end_turn


def test_the_game_is_won_in_state_win() -> None:
    gm, vm = build_game(StatePlayer)
    assert not vm.phase.is_won

    gm.set_state(StateWin)

    assert vm.phase.is_won


def test_can_rollback_last_action_uses_the_local_player_and_one_action() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    gm.can_reverse_result = True
    vm = GameViewModel(gm)
    gm.can_reverse_calls.clear()  # already asked once, to show the undo button

    assert vm.phase.can_rollback_last_action()
    assert gm.can_reverse_calls == [(gm.player_index, 1)]

    gm.can_reverse_result = False
    assert not vm.phase.can_rollback_last_action()


# --- saving -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("state_type", "expected"),
    [(StateRollDice, True), (StateAssignDice, False), (StatePlayer, False), (StateMonster, True)],
)
def test_game_can_be_saved_only_between_two_turns(state_type, expected) -> None:
    _, vm = build_game(state_type)

    assert vm.phase.can_save is expected


def test_a_dead_player_can_not_save_the_game() -> None:
    gm = build_game_manager()
    gm.set_state(StateMonster)
    gm.map.players[0].hp = 0

    assert GameViewModel(gm).phase.can_save is False


def test_player_1_has_the_settings() -> None:
    assert GameViewModel(build_game_manager()).phase.shows_settings is True


def test_player_2_has_no_settings() -> None:
    phase = GameViewModel(build_player_2_game_manager()).phase

    assert phase.shows_settings is False
    assert phase.can_save is False


@pytest.mark.parametrize("state_type", [StateRollDice, StateMonster])
def test_a_game_with_a_bot_partner_can_not_be_saved_while_the_player_is_dead(state_type) -> None:
    coop = game_with_a_bot_partner()
    coop.manager.state = state_type(coop.manager.board)
    coop.board().players[0].hp = 0

    assert GameViewModel(coop).phase.can_save is False


# --- the end of the game, and a dead player in multiplayer --------------------


def test_a_dead_player_watches_the_other_one_instead_of_losing() -> None:
    gm = build_multiplayer_game_manager(StateMonster)
    vm = GameViewModel(gm)
    vm.context.player.hp = 0

    assert vm.context.is_spectating is True
    assert vm.phase.is_game_over is False
    assert vm.phase.can_roll_dice is False
    assert vm.phase.waiting_button_state == (True, WaitingButtonStatus.SPECTATING)

    gm.set_state(StateRollDice)
    assert vm.phase.can_roll_dice is False


def test_the_game_is_lost_once_every_player_is_dead() -> None:
    vm = GameViewModel(build_multiplayer_game_manager(StateGameOver))

    assert vm.phase.is_game_over is True


def test_a_solo_player_dead_after_the_monsters_has_lost() -> None:
    _, vm = build_game(StateMonster)
    vm.context.player.hp = 0

    assert vm.context.is_spectating is False
    assert vm.phase.is_game_over is True


def test_the_game_waits_while_the_connection_comes_back() -> None:
    gm = build_multiplayer_game_manager(StateRollDice)
    gm.index = 0
    phase = GameViewModel(gm).phase
    assert phase.can_roll_dice is True

    gm.reconnecting = True

    assert phase.waiting_button_state == (True, WaitingButtonStatus.RECONNECTING)
    assert phase.can_roll_dice is False
    gm.set_state(StatePlayer)
    assert phase.can_end_turn is False


# --- a game played by the bot -------------------------------------------------


def test_a_game_played_by_the_bot_has_no_settings() -> None:
    vm = GameViewModel(bot_game(), save_service=FakeSaveService())

    assert vm.context.is_bot_game is True
    assert vm.phase.shows_settings is False
    assert vm.phase.can_save is False


def test_the_player_can_not_play_a_game_played_by_the_bot() -> None:
    vm = GameViewModel(bot_game(), save_service=FakeSaveService())

    assert vm.phase.can_roll_dice is False


def test_the_player_can_not_end_the_turn_of_the_bot() -> None:
    vm = GameViewModel(bot_game(StatePlayer), save_service=FakeSaveService())

    assert vm.phase.can_end_turn is False


def test_no_turn_indicator_while_the_bot_plays_the_game() -> None:
    coop = game_with_a_bot_partner()
    coop.bot_driver = BotDriver(BotPlayer(Genome.default()), coop.manager, turn=coop.turn)
    for player in (0, 1):
        coop.turn.execute(DefinedRollDiceAction(player, [(3, 4, 5)]))
    for player in (0, 1):
        coop.turn.execute(AssignDiceAction(player, 0, 1, 2))
    coop.turn.end_turn(0)  # au tour du bot partenaire

    assert GameViewModel(coop).phase.waiting_button_state == (False, None)
