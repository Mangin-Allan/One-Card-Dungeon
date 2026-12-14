"""What the map of the game screen shows."""

from dataclasses import dataclass


@dataclass(frozen=True)
class BoardInfo:
    """
    What the map shows.

    Attributes:
        level (int): The index of the level, from 0: the map is made again when it changes.
        entities (tuple[tuple[int, int, int], ...]): The hp, the column and the row of each monster,
            then of each player: their tiles are redrawn when they change.
        move_zone (frozenset[tuple[int, int]]): The tiles the player can move to.
        attack_zone (frozenset[tuple[int, int]]): The tiles of the monsters the player can attack.
    """

    level: int
    entities: tuple[tuple[int, int, int], ...]
    move_zone: frozenset[tuple[int, int]]
    attack_zone: frozenset[tuple[int, int]]
