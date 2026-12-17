"""The assignment of the rolled dice to the player's stats, independent from pygame."""

from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.interfaces.IAction import IAction


class DiceAssignmentViewModel:
    """
    Which die is in which slot, for a player without a dice skill. It knows nothing about pygame.
    A player with a dice skill gets a subclass (see DiceAssignmentRangerViewModel).

    Attributes:
        dices (tuple[int, int, int]): The values of the 3 rolled dice (player.dices).
        slots (dict[DiceSlot, int]): The index of the die put in each filled slot.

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
        is_complete (property) -> bool:
            If every needed slot has a die.
        to_indices(self) -> tuple[int, int, int]:
            The (move, attack, defense) die indices.
        actions(self, player: int) -> list[IAction]:
            The actions giving the dice to the stats, in their order.
    """

    def __init__(self, dices: tuple[int, int, int]) -> None:
        """
        Create the view model: no die is assigned yet.

        Args:
            dices (tuple[int, int, int]): The values of the 3 rolled dice.
        """
        self.dices: tuple[int, int, int] = dices
        self.slots: dict[DiceSlot, int] = {}

    @property
    def available_slots(self) -> tuple[DiceSlot, ...]:
        """The slots a die can be put in: the move, the attack and the defense."""
        return self._available_slots_for(None)

    def _available_slots_for(self, die: int | None) -> tuple[DiceSlot, ...]:
        """
        The slots the given die can be put in (None: any die).

        Args:
            die (int | None): The die about to be moved.

        Returns:
            tuple[DiceSlot, ...]: The available slots, in the order of the cards.
        """
        return (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE)

    def first_empty_slot(self, die: int) -> DiceSlot | None:
        """Return the first available empty slot for a die, or None if there is none."""
        return next(
            (slot for slot in self._available_slots_for(die) if self.die_in(slot) is None),
            None,
        )

    def assign(self, die: int, slot: DiceSlot) -> None:
        """
        Put a die in a slot. If the slot holds another die, that die takes the
        previous slot of the moved die (or goes back to the tray if it had none).

        Args:
            die (int): The index of the die, between 0 and 2.
            slot (DiceSlot): The slot where the die is dropped.

        Raises:
            ValueError: If the slot is not available.
        """
        if slot not in self._available_slots_for(die):
            raise ValueError(f"No die can go to {slot.value}.")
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
            bool: True if the move, the attack and the defense have a die.
        """
        return all(slot in self.slots for slot in (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE))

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

    def actions(self, player: int) -> list[IAction]:
        """
        The actions giving the dice to the stats, to execute in their order.

        Args:
            player (int): The index of the player on the map.

        Returns:
            list[IAction]: The assignment of the dice.

        Raises:
            ValueError: If a slot is still empty.
        """
        return [AssignDiceAction(player, *self.to_indices())]
