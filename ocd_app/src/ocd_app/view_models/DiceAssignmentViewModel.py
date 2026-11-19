"""The assignment of the rolled dice to the player's stats, independent from pygame."""

from enum import Enum


class DiceSlot(Enum):
    """The stats a die can be assigned to. The value is the name of the icon asset."""

    MOVE = "move"
    ATTACK = "attack"
    DEFENSE = "defense"
    RANGE = "range"  # only for the ranger's skill, instead of the move


class DiceAssignmentViewModel:
    """
    Which die is in which slot. It knows nothing about pygame.

    Attributes:
        dices (tuple[int, int, int]): The values of the 3 rolled dice (player.dices).
        slots (dict[DiceSlot, int]): The index of the die put in each filled slot.
        range_slot (bool): Whether a die can go to the range instead of the move (the ranger's skill).

    Methods:
        available_slots (property) -> tuple[DiceSlot, ...]:
            The slots a die can be put in.
        assign(self, die: int, slot: DiceSlot) -> None:
            Put a die in a slot, swapping with the die already there.
        unassign(self, die: int) -> None:
            Take a die out of its slot.
        slot_of(self, die: int) -> DiceSlot | None:
            The slot of a die.
        die_in(self, slot: DiceSlot) -> int | None:
            The die in a slot.
        is_complete(self) -> bool:
            If the attack, the defense and the move (or the range) have a die.
        to_indices(self) -> tuple[int | None, int, int]:
            The indices expected by AssignDiceAction.
        range_die (property) -> int | None:
            The die put on the range, None if the move got it.
    """

    def __init__(self, dices: tuple[int, int, int], range_slot: bool = False) -> None:
        """
        Create the view model: no die is assigned yet.

        Args:
            dices (tuple[int, int, int]): The values of the 3 rolled dice.
            range_slot (bool): Whether a die can go to the range instead of the move.
        """
        self.dices: tuple[int, int, int] = dices
        self.slots: dict[DiceSlot, int] = {}
        self.range_slot = range_slot

    @property
    def available_slots(self) -> tuple[DiceSlot, ...]:
        """The slots a die can be put in: the range only with the ranger's skill,
        and no move while a die is on the range (it replaces the move)."""
        return self._available_slots_without(None)

    def _available_slots_without(self, die: int | None) -> tuple[DiceSlot, ...]:
        """The available slots, as if the given die was back in the tray (None: as they are)."""
        if not self.range_slot:
            return (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE)
        range_die = self.slots.get(DiceSlot.RANGE)
        if range_die is not None and range_die != die:
            return (DiceSlot.ATTACK, DiceSlot.DEFENSE, DiceSlot.RANGE)
        return (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE, DiceSlot.RANGE)

    def assign(self, die: int, slot: DiceSlot) -> None:
        """
        Put a die in a slot. If the slot holds another die, that die takes the
        previous slot of the moved die (or goes back to the tray if it had none).
        A die put on the range sends the die of the move back to the tray.

        Args:
            die (int): The index of the die, between 0 and 2.
            slot (DiceSlot): The slot where the die is dropped.

        Raises:
            ValueError: If the slot is not available (the range without the ranger's skill,
                the move while a die is on the range).
        """
        if slot not in self._available_slots_without(die):
            raise ValueError(f"No die can go to {slot.value}.")
        if slot is DiceSlot.RANGE:
            move_die = self.die_in(DiceSlot.MOVE)
            if move_die is not None and move_die != die:
                self.unassign(move_die)
        previous: DiceSlot | None = self.slot_of(die)
        other: int | None = self.die_in(slot)
        self.unassign(die)
        if other is not None and previous is not None:
            self.slots[previous] = other
        self.slots[slot] = die

    def unassign(self, die: int) -> None:
        """
        Take a die out of its slot, it goes back to the tray.

        Args:
            die (int): The index of the die.
        """
        slot: DiceSlot | None = self.slot_of(die)
        if slot is not None:
            del self.slots[slot]

    def slot_of(self, die: int) -> DiceSlot | None:
        """
        Args:
            die (int): The index of the die.

        Returns:
            DiceSlot | None: The slot of the die, None if it is in the tray.
        """
        return next((slot for slot, assigned in self.slots.items() if assigned == die), None)

    def die_in(self, slot: DiceSlot) -> int | None:
        """
        Args:
            slot (DiceSlot): The slot.

        Returns:
            int | None: The index of the die in the slot, None if it is empty.
        """
        return self.slots.get(slot)

    @property
    def is_complete(self) -> bool:
        """
        Returns:
            bool: True if the attack, the defense and the move (or the range) have a die:
            the 3 dice are placed and the attack and the defense have one.
        """
        return len(self.slots) == 3 and DiceSlot.ATTACK in self.slots and DiceSlot.DEFENSE in self.slots

    def to_indices(self) -> tuple[int | None, int, int]:
        """
        Returns:
            tuple[int | None, int, int]: The (move, attack, defense) die indices, ready for AssignDiceAction.
            The move is None when its die went to the range.

        Raises:
            ValueError: If the assignment is not complete.
        """
        if not self.is_complete:
            raise ValueError("Every slot needs a die.")
        return (self.slots.get(DiceSlot.MOVE), self.slots[DiceSlot.ATTACK], self.slots[DiceSlot.DEFENSE])

    @property
    def range_die(self) -> int | None:
        """The die put on the range (the ranger's skill), None if the move got it."""
        return self.slots.get(DiceSlot.RANGE)
