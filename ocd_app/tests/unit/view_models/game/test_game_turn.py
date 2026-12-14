from ctypes import ArgumentError
from unittest.mock import Mock

import pytest
from fakes.FakeSaveService import FakeSaveService
from fakes.GameScenes import (
    bot_game,
    build_game,
    build_game_manager,
    build_multiplayer_game_manager,
    build_skill_scene,
    build_with_audio,
    full_assignment,
    game_with_a_bot_partner,
)
from ocd_app.services.SoundEffect import SoundEffect
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.view_models.game.model.WaitingButtonStatus import WaitingButtonStatus
from ocd_app.view_models.GameViewModel import GameViewModel
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice

# --- the actions of the turn, in their order ----------------------------------


def test_each_action_is_done_in_its_state_only() -> None:
    gm = build_game_manager()

    # RollDice phase
    gm.set_state(StateRollDice)
    vm = GameViewModel(gm)
    turn = vm.turn
    assert not turn.assign_dice(full_assignment(vm))
    assert not turn.end_turn()

    gm.on_next = lambda: gm.set_state(StateAssignDice)
    assert turn.roll_dice()
    assert isinstance(gm.executed[-1], RollDiceAction)

    # AssignDice phase
    assert not turn.roll_dice()
    assert not turn.end_turn()

    gm.on_next = lambda: gm.set_state(StatePlayer)
    assert turn.assign_dice(full_assignment(vm))
    assert isinstance(gm.executed[-1], AssignDiceAction)

    # StatePlayer phase (End Turn)
    assert not turn.roll_dice()
    assert not turn.assign_dice(full_assignment(vm))

    gm.on_next = lambda: gm.set_state(StateMonster)
    assert turn.end_turn()
    assert vm.context.is_state_active(StateMonster)


def test_the_actions_return_false_when_next_does_not_change_the_state() -> None:
    # without on_next, next() keeps the same state: the action must report no change
    gm = build_game_manager()

    gm.set_state(StateRollDice)
    assert not GameViewModel(gm).turn.roll_dice()

    gm.set_state(StateAssignDice)
    vm = GameViewModel(gm)
    assert not vm.turn.assign_dice(full_assignment(vm))

    gm.set_state(StatePlayer)
    assert not GameViewModel(gm).turn.end_turn()


def test_roll_dice_in_state_monster_advances_and_rolls() -> None:
    gm, vm, audio = build_with_audio(StateMonster)

    # in StateMonster, next transitions to StateRollDice, then rolling advances to StateAssignDice
    def handle_next() -> None:
        if isinstance(gm.state(), StateMonster):
            gm.set_state(StateRollDice)
        elif isinstance(gm.state(), StateRollDice):
            gm.set_state(StateAssignDice)

    gm.on_next = handle_next

    assert vm.phase.can_roll_dice
    assert vm.turn.roll_dice()
    assert vm.context.is_state_active(StateAssignDice)
    assert vm.info.turn_number == 2
    audio.play.assert_called_once_with(SoundEffect.DICE)


def test_after_the_monsters_one_click_rolls_the_dice_in_multiplayer() -> None:
    gm = build_multiplayer_game_manager(StateMonster)

    GameViewModel(gm).turn.roll_dice()

    assert gm.next_calls == 1
    assert [type(action) for action in gm.executed] == [RollDiceAction]


# --- moves and attacks --------------------------------------------------------


def test_create_move_action() -> None:
    action = GameViewModel(build_game_manager()).turn.create_move_action(2, 1)

    assert isinstance(action, MoveAction)
    assert (action.player, action.new_x, action.new_y) == (0, 2, 1)


def test_move_player_ignored_when_not_in_state_player() -> None:
    gm, vm = build_game(StateRollDice)

    assert not vm.turn.move_player(1, 0)
    assert (gm.map.players[0].posx, gm.map.players[0].posy) == (0, 0)


def test_move_player_during_state_player_success() -> None:
    gm, vm = build_game(StatePlayer)
    initial_move = gm.map.players[0].move_total

    assert vm.turn.move_player(1, 0)
    assert (gm.map.players[0].posx, gm.map.players[0].posy) == (1, 0)
    # Orthogonal movement costs 2 points
    assert gm.map.players[0].move_total == initial_move - 2


def test_move_player_during_state_player_invalid_move_returns_false() -> None:
    gm, vm = build_game(StatePlayer)

    # (1, 1) is a wall tile (walkable=False)
    assert not vm.turn.move_player(1, 1)
    assert (gm.map.players[0].posx, gm.map.players[0].posy) == (0, 0)

    # (99, 99) is out of bounds
    assert not vm.turn.move_player(99, 99)


def test_attack_monster_during_state_player() -> None:
    gm = build_game_manager()
    gm.set_state(StatePlayer)
    player, monster = gm.map.players[0], gm.map.monsters[0]
    # Place player adjacent to monster (monster is at (2, 2))
    player.posx, player.posy, player.attack_total = 2, 1, 4
    monster.defense, monster.hp = 1, 5

    assert GameViewModel(gm).turn.attack_monster(0)

    # Monster took damage and player attack_total is decremented by monster.defense
    assert monster.hp == 4
    assert player.attack_total == 3


def test_attack_monster_ignored_when_not_in_state_player() -> None:
    _, vm = build_game(StateRollDice)

    assert not vm.turn.attack_monster(0)


# --- the clicks on the grid ---------------------------------------------------


def build_attack_scene(state_type: type = StatePlayer) -> GameViewModel:
    """The player at (1, 2), next to the monster at (2, 2), with enough attack to hit it."""
    gm, vm = build_game(state_type)
    player = gm.map.players[0]
    player.posx, player.posy, player.attack_total = 1, 2, 3
    return vm


def test_on_grid_click_attacks_the_selected_monster_or_moves() -> None:
    vm = build_attack_scene()
    player, monster = vm.context.player, vm.context.monster

    # Click on the player, then on the monster tile (2, 2): attack
    assert vm.turn.on_grid_click(1, 2)
    assert vm.turn.on_grid_click(2, 2)
    assert monster.hp == 4
    assert player.attack_total == 2

    # Click on empty reachable tile (0, 2) triggers move
    player.move_total = 4
    assert vm.turn.on_grid_click(0, 2)
    assert (player.posx, player.posy, player.move_total) == (0, 2, 2)


def test_a_click_on_the_player_hides_both_zones() -> None:
    vm = build_attack_scene()

    assert vm.turn.on_grid_click(1, 2)

    assert vm.info.zones_hidden
    assert vm.info.attack_zone == frozenset()
    assert vm.info.move_zone == frozenset()


def test_a_second_click_on_the_player_shows_the_zones_again() -> None:
    vm = build_attack_scene()
    vm.turn.on_grid_click(1, 2)

    vm.turn.on_grid_click(1, 2)

    assert not vm.info.zones_hidden
    assert vm.info.attack_zone == {(2, 2)}


def test_a_click_on_a_monster_in_the_attack_zone_attacks_it() -> None:
    vm = build_attack_scene()

    assert vm.turn.on_grid_click(2, 2)

    assert vm.context.monster.hp == 4


def test_a_click_on_a_monster_out_of_range_does_not_attack() -> None:
    vm = build_attack_scene()
    vm.context.player.posx, vm.context.player.posy = 0, 0

    assert not vm.turn.on_grid_click(2, 2)

    assert vm.context.monster.hp == 5


def test_a_click_on_a_monster_without_enough_attack_does_not_attack() -> None:
    vm = build_attack_scene()
    vm.context.monster.defense = 4  # the player has 3 attack points

    assert not vm.turn.on_grid_click(2, 2)

    assert vm.context.monster.hp == 5


def test_a_click_does_nothing_before_the_dice_are_assigned() -> None:
    vm = build_attack_scene(StateAssignDice)

    assert not vm.turn.on_grid_click(1, 2)

    assert not vm.info.zones_hidden


def test_the_player_can_not_move_the_bot() -> None:
    gm = bot_game(StatePlayer)
    vm = GameViewModel(gm, save_service=FakeSaveService())

    assert vm.turn.on_grid_click(1, 0) is False
    assert gm.executed == []


# --- undo ---------------------------------------------------------------------


def test_rollback_last_action_reverses_one_action() -> None:
    gm, vm = build_game(StatePlayer)

    assert vm.turn.rollback_last_action()
    assert gm.reverse_calls == 1


def test_rollback_last_action_returns_false_when_the_manager_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    gm, vm = build_game(StatePlayer)
    reverse = Mock(side_effect=ArgumentError("not reversible"))
    monkeypatch.setattr(gm, "reverse", reverse)

    assert not vm.turn.rollback_last_action()
    reverse.assert_called_once_with(1)


# --- sounds -------------------------------------------------------------------


def test_a_move_plays_the_move_sound() -> None:
    _, vm, audio = build_with_audio(StatePlayer)

    vm.turn.move_player(1, 0)

    audio.play.assert_called_once_with(SoundEffect.MOVE)


def test_a_refused_move_plays_nothing() -> None:
    _, vm, audio = build_with_audio(StatePlayer)

    vm.turn.move_player(1, 1)  # wall

    audio.play.assert_not_called()


def test_an_attack_plays_the_attack_sound() -> None:
    gm, vm, audio = build_with_audio(StatePlayer)
    player = gm.map.players[0]
    player.posx, player.posy, player.attack_total = 2, 1, 4

    vm.turn.attack_monster(0)

    audio.play.assert_called_once_with(SoundEffect.ATTACK)


def test_a_dice_roll_plays_the_dice_sound() -> None:
    gm, vm, audio = build_with_audio(StateRollDice)
    gm.on_next = lambda: gm.set_state(StateAssignDice)

    vm.turn.roll_dice()

    audio.play.assert_called_once_with(SoundEffect.DICE)


def end_turn_with_real_monster_attack(defense: int, next_to_monster: bool = True) -> Mock:
    """End the player's turn: entering the real StateMonster moves the monster and applies its attack."""
    gm, vm, audio = build_with_audio(StatePlayer)
    player = gm.map.players[0]
    player.defense_total = defense
    gm.map.monsters[0].range = 2  # one orthogonal step
    if next_to_monster:
        player.posx, player.posy = 2, 1
    gm.on_next = lambda: gm.set_state(StateMonster)

    vm.turn.end_turn()

    return audio


def test_a_monster_hit_plays_the_attack_sound() -> None:
    audio = end_turn_with_real_monster_attack(defense=1)  # 2 attack // 1 defense = 2 damage

    audio.play.assert_called_once_with(SoundEffect.ATTACK)


def test_a_monster_attack_without_damage_plays_the_block_sound() -> None:
    audio = end_turn_with_real_monster_attack(defense=5)  # 2 attack // 5 defense = 0 damage

    audio.play.assert_called_once_with(SoundEffect.BLOCK)


def test_a_monster_out_of_range_plays_nothing() -> None:
    audio = end_turn_with_real_monster_attack(defense=1, next_to_monster=False)

    audio.play.assert_not_called()


def test_the_end_of_the_monster_turn_plays_only_the_dice() -> None:
    gm, vm, audio = build_with_audio(StatePlayer)
    player = gm.map.players[0]
    player.posx, player.posy = 2, 1
    gm.set_state(StateMonster)
    gm.on_next = lambda: gm.set_state(StateRollDice)

    vm.turn.roll_dice()

    audio.play.assert_called_once_with(SoundEffect.DICE)


# --- skills and dice ----------------------------------------------------------


def test_use_skill_rolls_the_dice_again_with_the_dice_sound(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ocd_lib.actions.player_actions.WitchAction.randint", lambda a, b: 6)
    _, vm, audio = build_skill_scene("Witch")
    assert vm.phase.can_use_skill

    assert vm.turn.use_skill()

    assert vm.info.player_dice == (6, 6, 6)
    audio.play.assert_called_once_with(SoundEffect.DICE)
    assert not vm.phase.can_use_skill


def test_the_skill_is_only_used_before_the_dice_are_assigned() -> None:
    gm, vm, audio = build_skill_scene("Witch")
    gm.set_state(StatePlayer)

    assert not vm.phase.can_use_skill
    assert not vm.turn.use_skill()
    audio.play.assert_not_called()


def test_the_skill_is_gone_once_the_dice_are_given_while_the_partner_still_places_theirs() -> None:
    coop = game_with_a_bot_partner(character="Witch")
    vm = GameViewModel(coop, audio=Mock())
    vm.commands.roll()
    assert vm.screen.controls.value.skill_shown
    assert vm.phase.can_use_skill

    assert vm.turn.assign_dice(full_assignment(vm))
    vm.screen.refresh()

    assert vm.context.is_state_active(StateAssignDice)  # the partner has not assigned yet
    assert not vm.screen.controls.value.skill_shown
    assert not vm.phase.can_use_skill
    assert not vm.turn.use_skill()


def test_assign_dice_executes_the_actions_of_the_assignment() -> None:
    gm, vm, _ = build_skill_scene("Ranger")
    gm.on_next = lambda: gm.set_state(StatePlayer)
    assignment = vm.turn.new_dice_assignment()
    assignment.assign(0, DiceSlot.RANGE)
    assignment.assign(1, DiceSlot.ATTACK)
    assignment.assign(2, DiceSlot.DEFENSE)

    assert vm.turn.assign_dice(assignment)

    assert [type(action) for action in gm.executed] == [RangerAction, AssignDiceAction]
    player = gm.map.players[0]
    assert vm.info.player_stats.range == player.range + 1  # the range card shows the range of the turn


def test_assign_dice_refuses_an_incomplete_assignment() -> None:
    gm, vm, _ = build_skill_scene("PlayerBase")

    assert not vm.turn.assign_dice(vm.turn.new_dice_assignment())
    assert gm.executed == []


# --- rewards of the end of level ----------------------------------------------


@pytest.mark.parametrize(
    ("stats", "stat_name"),
    [((1, 0, 0, 0), "move"), ((0, 1, 0, 0), "attack"), ((0, 0, 1, 0), "defense"), ((0, 0, 0, 1), "range")],
)
def test_a_stat_reward_upgrades_the_chosen_stat(stats, stat_name) -> None:
    gm = build_game_manager()
    player = gm.map.players[0]
    before = {name: getattr(player, name) for name in ("move", "attack", "defense", "range")}

    GameViewModel(gm).turn.upgrade_player_stat(stats)

    after = {name: getattr(player, name) for name in before}
    assert after == {name: before[name] + (name == stat_name) for name in before}


def test_the_reward_popup_is_not_opened_again_once_the_reward_is_chosen() -> None:
    vm = GameViewModel(build_multiplayer_game_manager(StateEndLvl))
    assert vm.phase.should_open_end_level is True

    vm.turn.heal_player()

    assert vm.phase.should_open_end_level is False
    assert vm.phase.waiting_button_state == (True, WaitingButtonStatus.WAITING_FOR_PARTNER)
