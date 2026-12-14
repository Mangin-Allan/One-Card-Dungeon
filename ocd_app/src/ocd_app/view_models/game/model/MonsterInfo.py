"""What the monster panel of the game screen shows."""

from dataclasses import dataclass

from ocd_app.view_models.game.model.Stats import Stats


@dataclass(frozen=True)
class MonsterInfo:
    """
    What the monster panel shows.

    Attributes:
        level (int): The index of the level, from 0.
        turn (int): The current turn, from 1.
        name (str): The name of the monster, which is also the name of its picture.
        stats (Stats): Its move, attack, defense and range.
    """

    level: int
    turn: int
    name: str
    stats: Stats
