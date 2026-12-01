import pytest
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_lib.actions.AssignDiceAction import AssignDiceAction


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


def test_the_player_has_no_range_slot() -> None:
    assert DiceAssignmentViewModel((1, 2, 3)).available_slots == (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE)


def test_first_empty_slot_is_returned_in_card_order() -> None:
    vm = DiceAssignmentViewModel((1, 2, 3))
    vm.assign(0, DiceSlot.MOVE)

    assert vm.first_empty_slot(1) is DiceSlot.ATTACK


def test_first_empty_slot_returns_none_when_every_slot_is_filled() -> None:
    vm = DiceAssignmentViewModel((1, 2, 3))
    vm.assign(0, DiceSlot.MOVE)
    vm.assign(1, DiceSlot.ATTACK)
    vm.assign(2, DiceSlot.DEFENSE)

    assert vm.first_empty_slot(0) is None


def test_a_die_can_not_go_to_the_range() -> None:
    with pytest.raises(ValueError):
        DiceAssignmentViewModel((1, 2, 3)).assign(0, DiceSlot.RANGE)


def test_the_actions_assign_the_dice_to_the_stats() -> None:
    vm = DiceAssignmentViewModel((1, 2, 3))
    vm.assign(2, DiceSlot.MOVE)
    vm.assign(0, DiceSlot.ATTACK)
    vm.assign(1, DiceSlot.DEFENSE)

    (action,) = vm.actions(player=1)

    assert isinstance(action, AssignDiceAction)
    assert (action.player, action.move_dice_index, action.attack_dice_index, action.defense_dice_index) == (1, 2, 0, 1)
