import pytest
from ocd_app.view_models.DiceAssignmentViewModel import (
    DiceAssignmentViewModel,
    DiceSlot,
)


def test_new_dice_are_not_assigned() -> None:
    vm = DiceAssignmentViewModel((4, 2, 6))
    assert vm.dices == (4, 2, 6)
    assert vm.slot_of(0) is None
    assert not vm.is_complete


def test_assign_puts_the_die_in_the_slot() -> None:
    vm = DiceAssignmentViewModel((4, 2, 6))
    vm.assign(1, DiceSlot.ATTACK)
    assert vm.slot_of(1) is DiceSlot.ATTACK
    assert vm.slot_of(0) is None


def test_moving_a_die_frees_its_previous_slot() -> None:
    vm = DiceAssignmentViewModel((4, 2, 6))
    vm.assign(0, DiceSlot.MOVE)
    vm.assign(0, DiceSlot.DEFENSE)
    assert vm.slot_of(0) is DiceSlot.DEFENSE
    assert vm.die_in(DiceSlot.MOVE) is None


def test_dropping_on_an_occupied_slot_swaps_the_dice() -> None:
    vm = DiceAssignmentViewModel((4, 2, 6))
    vm.assign(0, DiceSlot.MOVE)
    vm.assign(1, DiceSlot.ATTACK)
    vm.assign(1, DiceSlot.MOVE)
    assert vm.die_in(DiceSlot.MOVE) == 1
    assert vm.die_in(DiceSlot.ATTACK) == 0


def test_dropping_an_unassigned_die_on_an_occupied_slot_unassigns_the_other() -> None:
    vm = DiceAssignmentViewModel((4, 2, 6))
    vm.assign(0, DiceSlot.MOVE)
    vm.assign(1, DiceSlot.MOVE)
    assert vm.die_in(DiceSlot.MOVE) == 1
    assert vm.slot_of(0) is None


def test_all_slots_filled_gives_move_attack_defense_indices() -> None:
    vm = DiceAssignmentViewModel((4, 2, 6))
    vm.assign(2, DiceSlot.MOVE)
    vm.assign(0, DiceSlot.ATTACK)
    vm.assign(1, DiceSlot.DEFENSE)
    assert vm.is_complete
    assert vm.to_indices() == (2, 0, 1)


def test_indices_require_every_slot() -> None:
    vm = DiceAssignmentViewModel((4, 2, 6))
    vm.assign(0, DiceSlot.MOVE)
    with pytest.raises(ValueError):
        vm.to_indices()


def test_unassign_frees_the_slot() -> None:
    vm = DiceAssignmentViewModel((4, 2, 6))
    vm.assign(0, DiceSlot.MOVE)
    vm.unassign(0)
    assert vm.slot_of(0) is None
    assert vm.die_in(DiceSlot.MOVE) is None


# --- the range slot of the ranger's skill -----------------------------------


def test_the_range_slot_is_only_there_with_the_ranger_skill() -> None:
    assert DiceSlot.RANGE not in DiceAssignmentViewModel((1, 2, 3)).available_slots
    assert DiceSlot.RANGE in DiceAssignmentViewModel((1, 2, 3), range_slot=True).available_slots


def test_a_die_can_not_go_to_the_range_without_the_skill() -> None:
    with pytest.raises(ValueError):
        DiceAssignmentViewModel((1, 2, 3)).assign(0, DiceSlot.RANGE)


def test_a_die_on_the_range_replaces_the_move() -> None:
    vm = DiceAssignmentViewModel((1, 2, 3), range_slot=True)
    vm.assign(0, DiceSlot.RANGE)
    vm.assign(1, DiceSlot.ATTACK)
    vm.assign(2, DiceSlot.DEFENSE)

    assert vm.is_complete
    assert vm.to_indices() == (None, 1, 2)
    assert vm.range_die == 0


def test_the_defense_still_needs_a_die_with_the_range() -> None:
    vm = DiceAssignmentViewModel((1, 2, 3), range_slot=True)
    vm.assign(0, DiceSlot.RANGE)
    vm.assign(1, DiceSlot.ATTACK)

    assert not vm.is_complete


def test_a_die_on_the_range_hides_the_move_slot() -> None:
    vm = DiceAssignmentViewModel((1, 2, 3), range_slot=True)

    vm.assign(0, DiceSlot.RANGE)

    assert DiceSlot.MOVE not in vm.available_slots


def test_the_move_slot_comes_back_when_the_range_die_leaves() -> None:
    vm = DiceAssignmentViewModel((1, 2, 3), range_slot=True)
    vm.assign(0, DiceSlot.RANGE)

    vm.unassign(0)

    assert DiceSlot.MOVE in vm.available_slots


def test_a_die_on_the_range_sends_the_move_die_back_to_the_tray() -> None:
    vm = DiceAssignmentViewModel((1, 2, 3), range_slot=True)
    vm.assign(0, DiceSlot.MOVE)

    vm.assign(1, DiceSlot.RANGE)

    assert vm.slot_of(0) is None
    assert vm.die_in(DiceSlot.MOVE) is None


def test_a_die_can_not_go_to_the_hidden_move_slot() -> None:
    vm = DiceAssignmentViewModel((1, 2, 3), range_slot=True)
    vm.assign(0, DiceSlot.RANGE)

    with pytest.raises(ValueError):
        vm.assign(1, DiceSlot.MOVE)
