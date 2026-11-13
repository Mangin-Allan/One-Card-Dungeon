"""The assignment of the rolled dice to the player's stats, independent from pygame."""

from enum import Enum


class DiceSlot(Enum):
    """The stats a die can be assigned to. The value is the name of the icon asset."""

    MOVE = "move"
    ATTACK = "attack"
    DEFENSE = "defense"


class DiceAssignmentViewModel:
    """
    Which die is in which slot. It knows nothing about pygame.

    Attributes:
        dices (tuple[int, int, int]): The values of the 3 rolled dice (player.dices).
        slots (dict[DiceSlot, int]): The index of the die put in each filled slot.

    Methods:
        assign(self, die: int, slot: DiceSlot) -> None:
            Put a die in a slot, swapping with the die already there.
        unassign(self, die: int) -> None:
            Take a die out of its slot.
        slot_of(self, die: int) -> DiceSlot | None:
            The slot of a die.
        die_in(self, slot: DiceSlot) -> int | None:
            The die in a slot.
        is_complete(self) -> bool:
            If every slot has a die.
        to_indices(self) -> tuple[int, int, int]:
            The indices expected by AssignDiceAction.
    """

    def __init__(self, dices: tuple[int, int, int]) -> None:
        """
        Create the view model: no die is assigned yet.

        Args:
            dices (tuple[int, int, int]): The values of the 3 rolled dice.
        """
        self.dices: tuple[int, int, int] = dices
        self.slots: dict[DiceSlot, int] = {}

    def assign(self, die: int, slot: DiceSlot) -> None:
        """
        Put a die in a slot. If the slot holds another die, that die takes the
        previous slot of the moved die (or goes back to the tray if it had none).

        Args:
            die (int): The index of the die, between 0 and 2.
            slot (DiceSlot): The slot where the die is dropped.
        """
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
            bool: True if every slot has a die.
        """
        return len(self.slots) == len(DiceSlot)

    def to_indices(self) -> tuple[int, int, int]:
        """
        Returns:
            tuple[int, int, int]: The (move, attack, defense) die indices, ready for AssignDiceAction.

        Raises:
            ValueError: If a slot is still empty.
        """
        if not self.is_complete:
            raise ValueError("Every slot needs a die.")
        return (self.slots[DiceSlot.MOVE], self.slots[DiceSlot.ATTACK], self.slots[DiceSlot.DEFENSE])
