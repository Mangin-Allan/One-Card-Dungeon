"""The stats a die can be assigned to."""

from enum import Enum


class DiceSlot(Enum):
    """The stats a die can be assigned to. The value is the name of the icon asset."""

    MOVE = "move"
    ATTACK = "attack"
    DEFENSE = "defense"
    RANGE = "range"  # only for the ranger's skill, instead of the move
