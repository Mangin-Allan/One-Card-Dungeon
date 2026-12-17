"""The three dice of the game screen: their roll, and where the player puts them."""

from ocd_app.view_models.DiceAssignmentRangerViewModel import (
    DiceAssignmentRangerViewModel,
)
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceRollAnimation import DiceRollAnimation
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_app.view_models.DiceTrayViewModel import DiceTrayViewModel

ROLLED = (4, 2, 6)


def assigning(assignment: DiceAssignmentViewModel | None = None) -> DiceTrayViewModel:
    """The dice rolled, in the tray, waiting to be assigned."""
    dice = DiceTrayViewModel()
    dice.set_values(ROLLED)
    dice.set_assignment(DiceAssignmentViewModel(ROLLED) if assignment is None else assignment)
    return dice


def test_the_dice_are_not_rolled_yet_and_wait_in_the_tray() -> None:
    dice = DiceTrayViewModel()

    assert dice.faces.value == (0, 0, 0)
    assert dice.slots.value == (None, None, None)
    assert dice.available_slots.value == ()
    assert not dice.rolling.value
    assert not dice.complete.value


def test_the_slots_are_shown_while_the_dice_are_assigned_only() -> None:
    dice = assigning()

    assert dice.available_slots.value == (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE)

    dice.set_assignment(None)

    assert dice.available_slots.value == ()


def test_a_click_puts_a_die_in_the_first_free_slot_and_a_second_one_puts_it_back() -> None:
    dice = assigning()

    dice.click(1)
    dice.click(0)

    assert dice.slots.value == (DiceSlot.ATTACK, DiceSlot.MOVE, None)

    dice.click(1)

    assert dice.slots.value == (DiceSlot.ATTACK, None, None)


def test_the_dice_are_complete_once_every_slot_has_one() -> None:
    dice = assigning()
    for die in range(3):
        assert not dice.complete.value
        dice.click(die)

    assert dice.complete.value


def test_a_die_dropped_on_a_slot_takes_the_place_of_the_die_already_there() -> None:
    dice = assigning()
    dice.click(0)  # on the move

    dice.drop(2, DiceSlot.MOVE)

    assert dice.slots.value == (None, None, DiceSlot.MOVE)


def test_a_die_dropped_out_of_the_slots_goes_back_to_the_tray() -> None:
    dice = assigning()
    dice.click(0)

    dice.drop(0, None)

    assert dice.slots.value == (None, None, None)


def test_a_die_dropped_on_a_slot_not_shown_goes_back_to_the_tray() -> None:
    dice = assigning()  # not a ranger: no range slot
    dice.click(0)

    dice.drop(0, DiceSlot.RANGE)

    assert dice.slots.value == (None, None, None)


def test_a_die_on_the_range_of_the_ranger_hides_the_move_slot() -> None:
    dice = assigning(DiceAssignmentRangerViewModel(ROLLED))
    assert DiceSlot.RANGE in dice.available_slots.value

    dice.drop(0, DiceSlot.RANGE)

    assert dice.slots.value == (DiceSlot.RANGE, None, None)
    assert DiceSlot.MOVE not in dice.available_slots.value


def test_nothing_can_be_placed_outside_the_assignment() -> None:
    dice = DiceTrayViewModel()

    dice.click(0)
    dice.drop(1, DiceSlot.ATTACK)

    assert dice.slots.value == (None, None, None)


def test_the_dice_roll_for_a_while_then_show_their_values() -> None:
    dice = DiceTrayViewModel()

    dice.start_roll(ROLLED, DiceAssignmentViewModel(ROLLED))

    assert dice.rolling.value
    assert all(1 <= face <= 6 for face in dice.faces.value)

    dice.tick(DiceRollAnimation.DURATION_MS - 1)
    assert dice.rolling.value
    dice.tick(1)

    assert not dice.rolling.value
    assert dice.faces.value == ROLLED


def test_the_values_of_the_game_wait_for_the_end_of_the_roll() -> None:
    dice = DiceTrayViewModel()
    dice.start_roll(ROLLED, DiceAssignmentViewModel(ROLLED))
    rolling_faces = dice.faces.value

    dice.set_values(ROLLED)  # the game is published again meanwhile

    assert dice.faces.value == rolling_faces
    assert dice.rolling.value


def test_a_rolling_die_can_not_be_placed() -> None:
    dice = DiceTrayViewModel()
    dice.start_roll(ROLLED, DiceAssignmentViewModel(ROLLED))

    dice.click(0)
    dice.drop(1, DiceSlot.ATTACK)

    assert dice.slots.value == (None, None, None)

    dice.tick(DiceRollAnimation.DURATION_MS)
    dice.click(0)

    assert dice.slots.value == (DiceSlot.MOVE, None, None)


def test_a_tick_without_roll_changes_nothing() -> None:
    dice = assigning()
    seen: list[tuple[int, ...]] = []
    dice.faces.subscribe(seen.append)

    dice.tick(100)

    assert dice.faces.value == ROLLED
    assert seen == []
