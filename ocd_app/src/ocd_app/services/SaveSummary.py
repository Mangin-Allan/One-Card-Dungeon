"""A save as listed by the Load Game screen, without its content."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class SaveSummary:
    """
    A save of the logged player, as the API lists it.

    Attributes:
        id (int): The identifier of the save in the API.
        name (str): The identifier of the game, which names the save.
        saved_at (datetime): When the save was last written.
        players (tuple[str, ...]): The pseudos of the players of the game, in player order.

    Methods:
        title (property) -> str:
            The first player of the game, or the name of the save without players.
        partner (property) -> str:
            "WITH" the second player for a coop game, else "SOLO".
        date (property) -> str:
            The day and the hour of the save, in local time ("20/11/26 14:10").
    """

    id: int
    name: str
    saved_at: datetime
    players: tuple[str, ...] = ()

    @property
    def title(self) -> str:
        """The first player of the game, or the name of the save without players."""
        return self.players[0] if self.players else self.name

    @property
    def partner(self) -> str:
        """"WITH" the second player for a coop game ("WITH bob"), else "SOLO"."""
        return f"WITH {self.players[1]}" if len(self.players) > 1 else "SOLO"

    @property
    def date(self) -> str:
        """The day and the hour of the save, in local time ("20/11/26 14:10")."""
        return self.saved_at.astimezone().strftime("%d/%m/%y %H:%M")
