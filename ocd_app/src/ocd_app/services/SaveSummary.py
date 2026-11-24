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
        is_crash (bool): True for the crash copy of a game, left by a crash (autosave).
        base_id (int | None): For a crash copy, the save the game was loaded from.

    Methods:
        title (property) -> str:
            The first player of the game, or the name of the save without players.
        partner (property) -> str:
            "WITH" the second player for a coop game, else "SOLO".
        kind (property) -> str:
            The partner, followed by "CRASH" for a crash copy.
        save_id, crash_id (property) -> int | None:
            Where a game loaded from this save is saved, and its crash copy.
        date (property) -> str:
            The day and the hour of the save, in local time ("20/11/26 14:10").
    """

    id: int
    name: str
    saved_at: datetime
    players: tuple[str, ...] = ()
    is_crash: bool = False
    base_id: int | None = None

    @property
    def title(self) -> str:
        """The first player of the game, or the name of the save without players."""
        return self.players[0] if self.players else self.name

    @property
    def partner(self) -> str:
        """"WITH" the second player for a coop game ("WITH bob"), else "SOLO"."""
        return f"WITH {self.players[1]}" if len(self.players) > 1 else "SOLO"

    @property
    def kind(self) -> str:
        """The partner, and "CRASH" for a crash copy ("WITH bob - CRASH"), to tell it from the save."""
        return f"{self.partner} - CRASH" if self.is_crash else self.partner

    @property
    def save_id(self) -> int | None:
        """The save a game loaded from this one goes to: itself, or the save its crash copy comes from."""
        return self.base_id if self.is_crash else self.id

    @property
    def crash_id(self) -> int | None:
        """The crash copy a game loaded from this one goes on writing: itself if it is one."""
        return self.id if self.is_crash else None

    @property
    def date(self) -> str:
        """The day and the hour of the save, in local time ("20/11/26 14:10")."""
        return self.saved_at.astimezone().strftime("%d/%m/%y %H:%M")
