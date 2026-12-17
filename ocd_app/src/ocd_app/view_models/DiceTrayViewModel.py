"""The three dice of the game screen, independent from pygame: their faces, and where the player puts them."""

from ocd_app.ui.Observable import Observable
from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceRollAnimation import DiceRollAnimation
from ocd_app.view_models.DiceSlot import DiceSlot

DICE_COUNT = 3


class DiceTrayViewModel:
    """
    The dice of the game screen: the faces shown while they roll, then the slot of each die while
    the player assigns them (with the assignment of their character, see PlayerViewModel).

    Nothing can be placed while the dice roll, nor outside the assignment.

    Attributes:
        faces (Observable[tuple[int, ...]]): The face shown by each die (0: not rolled yet).
        rolling (Observable[bool]): Whether the dice roll.
        slots (Observable[tuple[DiceSlot | None, ...]]): The slot of each die, None in the tray.
        available_slots (Observable[tuple[DiceSlot, ...]]): The slots shown on the cards of the
            player while the dice are assigned, in the order of the cards (none otherwise).
        complete (Observable[bool]): Whether every needed slot has a die.
        assignment (DiceAssignmentViewModel | None): The dice being assigned, None outside the assignment.

    Methods:
        set_values(self, values: tuple[int, ...]) -> None:
            Show the faces of the dice, unless they roll.
        set_assignment(self, assignment: DiceAssignmentViewModel | None) -> None:
            Start or stop the assignment.
        start_roll(self, values: tuple[int, ...], assignment: DiceAssignmentViewModel) -> None:
            Roll the dice on the screen, then let them be assigned.
        tick(self, dt_ms: int) -> None:
            Move the roll forward.
        click(self, die: int) -> None:
            Put a die in the first free slot, or back in the tray.
        drop(self, die: int, slot: DiceSlot | None) -> None:
            Put a dragged die in a slot, or back in the tray.
    """

    def __init__(self) -> None:
        """Three dice not rolled yet, in the tray."""
        self.faces: Observable[tuple[int, ...]] = Observable((0,) * DICE_COUNT)
        self.rolling: Observable[bool] = Observable(False)
        self.slots: Observable[tuple[DiceSlot | None, ...]] = Observable((None,) * DICE_COUNT)
        self.available_slots: Observable[tuple[DiceSlot, ...]] = Observable(())
        self.complete: Observable[bool] = Observable(False)
        self.assignment: DiceAssignmentViewModel | None = None
        self._animation: DiceRollAnimation | None = None

    def set_values(self, values: tuple[int, ...]) -> None:
        """
        Show the faces of the dice, unless they roll (they show their values once stopped).

        Args:
            values (tuple[int, ...]): The value of each die (0: not rolled).
        """
        if self._animation is None:
            self.faces.value = tuple(values)

    def set_assignment(self, assignment: DiceAssignmentViewModel | None) -> None:
        """
        Start the assignment of the dice, or stop it with None (the dice go back to the tray).

        Args:
            assignment (DiceAssignmentViewModel | None): The dice to assign, with the slots already filled.
        """
        self.assignment = assignment
        self._publish()

    def start_roll(self, values: tuple[int, ...], assignment: DiceAssignmentViewModel) -> None:
        """
        Roll the dice on the screen: random faces for a while, then their values, then the assignment.

        Args:
            values (tuple[int, ...]): The values already rolled.
            assignment (DiceAssignmentViewModel): The assignment that follows the roll.
        """
        self.set_assignment(assignment)
        self._animation = DiceRollAnimation(values)
        self.faces.value = tuple(self._animation.faces)
        self.rolling.value = True

    def tick(self, dt_ms: int) -> None:
        """
        Move the roll forward (nothing when the dice do not roll). Called at each frame.

        Args:
            dt_ms (int): The time since the last frame, in milliseconds.
        """
        animation = self._animation
        if animation is None:
            return
        animation.advance(dt_ms)
        self.faces.value = tuple(animation.faces)
        if animation.finished:
            self._animation = None
            self.rolling.value = False

    def click(self, die: int) -> None:
        """
        A die clicked: it goes to the first free slot, or back in the tray if it was in a slot.

        Args:
            die (int): The index of the die.
        """
        assignment = self.assignment
        if assignment is None or self.rolling.value:
            return
        if assignment.slot_of(die) is not None:
            assignment.unassign(die)
        else:
            slot = assignment.first_empty_slot(die)
            if slot is not None:
                assignment.assign(die, slot)
        self._publish()

    def drop(self, die: int, slot: DiceSlot | None) -> None:
        """
        A die dropped: in a slot shown (swapped with the die already there), else back in the tray.

        Args:
            die (int): The index of the die.
            slot (DiceSlot | None): The slot under the mouse, None if there is none.
        """
        assignment = self.assignment
        if assignment is None or self.rolling.value:
            return
        if slot is None or slot not in assignment.available_slots:
            assignment.unassign(die)
        else:
            assignment.assign(die, slot)
        self._publish()

    def _publish(self) -> None:
        assignment = self.assignment
        if assignment is None:
            self.slots.value = (None,) * DICE_COUNT
            self.available_slots.value = ()
            self.complete.value = False
            return
        self.slots.value = tuple(assignment.slot_of(die) for die in range(DICE_COUNT))
        self.available_slots.value = assignment.available_slots
        self.complete.value = assignment.is_complete
