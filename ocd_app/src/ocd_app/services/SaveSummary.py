"""A save as listed by the Load Game screen, without its content."""

from dataclasses import dataclass
from datetime import datetime

from ocd_app.services.GameId import is_bot_game_id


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
        with_bot (property) -> bool:
            Whether the save is a game of the player with a bot partner.
        save_id, crash_id (property) -> int | None:
            Where a game loaded from this save is saved, and its crash copy.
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
    def is_multiplayer(self) -> bool:
        return len(self.players) > 1

    @property
    def with_bot(self) -> bool:
        """Whether the save is a game of the player with a bot partner (named by new_bot_game_id)."""
        return not self.is_multiplayer and is_bot_game_id(self.name)

    @property
    def save_id(self) -> int | None:
        """The save a game loaded from this one goes to: itself, or the save its crash copy comes from."""
        return self.base_id if self.is_crash else self.id

    @property
    def crash_id(self) -> int | None:
        """The crash copy a game loaded from this one goes on writing: itself if it is one."""
        return self.id if self.is_crash else None
