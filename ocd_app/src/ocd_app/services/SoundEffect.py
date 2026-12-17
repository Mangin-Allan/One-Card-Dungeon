"""The short sounds of the game."""

from enum import Enum


class SoundEffect(Enum):
    """The sound effects of the game. The value is the name of the file in assets/sounds."""

    MOVE = "move"
    ATTACK = "attack"
    BLOCK = "block"
    DICE = "dice"
