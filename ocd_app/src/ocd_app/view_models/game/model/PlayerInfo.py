"""What the panel of the player shows on the game screen."""

from dataclasses import dataclass

from ocd_app.view_models.game.model.Stats import Stats


@dataclass(frozen=True)
class PlayerInfo:
    """
    What the panel of the player shows.

    Attributes:
        name (str | None): The pseudo of the player (None: unknown, the screen shows a default name).
        base_stats (Stats): The move, attack, defense and range without the dice.
        total_stats (Stats): The same stats for this turn, with the dice.
    """

    name: str | None
    base_stats: Stats
    total_stats: Stats
