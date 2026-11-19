"""The assignment of the dice of a ranger who can still use their skill, independent from pygame."""

from ocd_app.view_models.DiceAssignmentViewModel import DiceAssignmentViewModel
from ocd_app.view_models.DiceSlot import DiceSlot
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.interfaces.IAction import IAction


class DiceAssignmentRangerViewModel(DiceAssignmentViewModel):
    """
    The dice of a ranger who can still use their skill: a die can go to the range instead of the move.
    Only created while the skill is available (see RangerPlayerViewModel).

    Attributes:
        dices (tuple[int, int, int]): The values of the 3 rolled dice (player.dices).
        slots (dict[DiceSlot, int]): The index of the die put in each filled slot.

    Methods:
        available_slots (property) -> tuple[DiceSlot, ...]:
            The slots a die can be put in: no move while a die is on the range.
        assign(self, die: int, slot: DiceSlot) -> None:
            Put a die in a slot. A die on the range sends the die of the move back to the tray.
        is_complete (property) -> bool:
            If the attack, the defense and the move or the range have a die.
        range_die (property) -> int | None:
            The die put on the range, None if the move got it.
        actions(self, player: int) -> list[IAction]:
            The skill of the ranger if a die is on the range, then the assignment of the dice.
    """

    def _available_slots_for(self, die: int | None) -> tuple[DiceSlot, ...]:
        """
        The slots the given die can be put in: the range too, and no move while
        another die is on the range (it replaces the move).

        Args:
            die (int | None): The die about to be moved (None: any die).

        Returns:
            tuple[DiceSlot, ...]: The available slots, in the order of the cards.
        """
        range_die = self.slots.get(DiceSlot.RANGE)
        if range_die is not None and range_die != die:
            return (DiceSlot.ATTACK, DiceSlot.DEFENSE, DiceSlot.RANGE)
        return (DiceSlot.MOVE, DiceSlot.ATTACK, DiceSlot.DEFENSE, DiceSlot.RANGE)

    def assign(self, die: int, slot: DiceSlot) -> None:
        """
        Put a die in a slot, like any player. A die put on the range sends the die of the move back to the tray.

        Args:
            die (int): The index of the die, between 0 and 2.
            slot (DiceSlot): The slot where the die is dropped.

        Raises:
            ValueError: If the slot is not available (the move while a die is on the range).
        """
        if slot is DiceSlot.RANGE and slot in self._available_slots_for(die):
            move_die = self.die_in(DiceSlot.MOVE)
            if move_die is not None and move_die != die:
                self.unassign(move_die)
        super().assign(die, slot)

    @property
    def is_complete(self) -> bool:
        """
        Returns:
            bool: True if the 3 dice are placed and the attack and the defense have one.
        """
        return len(self.slots) == 3 and DiceSlot.ATTACK in self.slots and DiceSlot.DEFENSE in self.slots

    @property
    def range_die(self) -> int | None:
        """The die put on the range, None if the move got it."""
        return self.slots.get(DiceSlot.RANGE)

    def actions(self, player: int) -> list[IAction]:
        """
        The skill of the ranger if a die is on the range (the move then gets no die),
        then the assignment of the dice.

        Args:
            player (int): The index of the ranger on the map.

        Returns:
            list[IAction]: The actions, in their order.

        Raises:
            ValueError: If the assignment is not complete.
        """
        range_die = self.range_die
        if range_die is None:
            return super().actions(player)
        if not self.is_complete:
            raise ValueError("Every slot needs a die.")
        return [
            RangerAction(player, range_die),
            AssignDiceAction(player, None, self.slots[DiceSlot.ATTACK], self.slots[DiceSlot.DEFENSE]),
        ]
