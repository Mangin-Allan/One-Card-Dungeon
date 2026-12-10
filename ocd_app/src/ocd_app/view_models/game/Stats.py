"""The four statistics of a monster or of a player, as the game screen shows them."""

from typing import NamedTuple


class Stats(NamedTuple):
    """
    The four statistics, in the order of the stat cards of the screen.

    Attributes:
        move (int): The move points.
        attack (int): The attack points.
        defense (int): The defense.
        range (int): The range of the attack.
    """

    move: int
    attack: int
    defense: int
    range: int
