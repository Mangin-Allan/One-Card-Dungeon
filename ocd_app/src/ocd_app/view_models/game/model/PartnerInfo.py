"""What the panel of the other player shows on the game screen."""

from dataclasses import dataclass

from ocd_app.view_models.game.model.Stats import Stats


@dataclass(frozen=True)
class PartnerInfo:
    """
    What the panel of the other player shows, in a game for two.

    Attributes:
        name (str): Their pseudo, or the name of their class.
        hp (int): Their hp, the pips of their die (an empty die once dead).
        stats (Stats): Their move, attack, defense and range for this turn.
        dice (tuple[int, int, int]): Their three dice.
    """

    name: str
    hp: int
    stats: Stats
    dice: tuple[int, int, int]
