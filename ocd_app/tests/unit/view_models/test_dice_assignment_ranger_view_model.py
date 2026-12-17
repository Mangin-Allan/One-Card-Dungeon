import pytest
from ocd_app.view_models.DiceAssignmentRangerViewModel import (
    DiceAssignmentRangerViewModel,
)
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction


def test_it_is_a_dice_assignment_with_a_range_slot() -> None:
    vm = DiceAssignmentRangerViewModel((1, 2, 3))

    assert isinstance(vm, DiceAssignmentViewModel)
    assert DiceSlot.RANGE in vm.available_slots


def test_a_die_on_the_range_replaces_the_move() -> None:
    vm = DiceAssignmentRangerViewModel((1, 2, 3))
    vm.assign(0, DiceSlot.RANGE)
    vm.assign(1, DiceSlot.ATTACK)
    vm.assign(2, DiceSlot.DEFENSE)

    assert vm.is_complete
    assert vm.range_die == 0


def test_the_defense_still_needs_a_die_with_the_range() -> None:
    vm = DiceAssignmentRangerViewModel((1, 2, 3))
    vm.assign(0, DiceSlot.RANGE)
    vm.assign(1, DiceSlot.ATTACK)

    assert not vm.is_complete


def test_a_die_on_the_range_hides_the_move_slot() -> None:
    vm = DiceAssignmentRangerViewModel((1, 2, 3))

    vm.assign(0, DiceSlot.RANGE)

    assert DiceSlot.MOVE not in vm.available_slots


def test_first_empty_slot_skips_move_when_a_die_is_on_the_range() -> None:
    vm = DiceAssignmentRangerViewModel((1, 2, 3))
    vm.assign(0, DiceSlot.RANGE)

    assert vm.first_empty_slot(1) is DiceSlot.ATTACK


def test_the_move_slot_comes_back_when_the_range_die_leaves() -> None:
    vm = DiceAssignmentRangerViewModel((1, 2, 3))
    vm.assign(0, DiceSlot.RANGE)

    vm.unassign(0)

    assert DiceSlot.MOVE in vm.available_slots


def test_a_die_on_the_range_sends_the_move_die_back_to_the_tray() -> None:
    vm = DiceAssignmentRangerViewModel((1, 2, 3))
    vm.assign(0, DiceSlot.MOVE)

    vm.assign(1, DiceSlot.RANGE)

    assert vm.slot_of(0) is None
    assert vm.die_in(DiceSlot.MOVE) is None


def test_a_die_can_not_go_to_the_hidden_move_slot() -> None:
    vm = DiceAssignmentRangerViewModel((1, 2, 3))
    vm.assign(0, DiceSlot.RANGE)

    with pytest.raises(ValueError):
        vm.assign(1, DiceSlot.MOVE)


def test_the_actions_use_the_skill_then_assign_without_move() -> None:
    vm = DiceAssignmentRangerViewModel((1, 2, 3))
    vm.assign(0, DiceSlot.RANGE)
    vm.assign(1, DiceSlot.ATTACK)
    vm.assign(2, DiceSlot.DEFENSE)

    skill, assignment = vm.actions(player=0)

    assert isinstance(skill, RangerAction)
    assert (skill.player, skill.energy_dice_index) == (0, 0)
    assert isinstance(assignment, AssignDiceAction)
    assert (assignment.move_dice_index, assignment.attack_dice_index, assignment.defense_dice_index) == (None, 1, 2)


def test_without_a_die_on_the_range_the_actions_are_a_normal_assignment() -> None:
    vm = DiceAssignmentRangerViewModel((1, 2, 3))
    vm.assign(0, DiceSlot.MOVE)
    vm.assign(1, DiceSlot.ATTACK)
    vm.assign(2, DiceSlot.DEFENSE)

    (action,) = vm.actions(player=0)

    assert isinstance(action, AssignDiceAction)
    assert action.move_dice_index == 0
