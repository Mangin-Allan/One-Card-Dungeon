"""Output DTO used to represent a save in API responses."""

from datetime import datetime

from pydantic import BaseModel


class SaveDTOOut(BaseModel):
    """Public representation of a save.

    ``data`` is populated only when reading one specific save. Collections
    normally return ``None`` to avoid downloading every stored content.

    Attributes:
        id (int): Generated numeric identifier of the save.
        name (str): Human-readable save name.
        id_player_1 (int | None): Optional identifier of the first player.
        id_player_2 (int | None): Optional identifier of the second player.
        players (list[str]): Usernames of the players, in player order (to recognize the save).
        data (str | None): Textual save content, or ``None`` in a collection.
        saved_at (datetime): Time of the last write of the save.
        is_crash (bool): ``True`` for the autosave copy of a game, left by a crash.
        id_base_save (int | None): For a crash save, the save the game was loaded from.
    """

    id: int
    name: str
    id_player_1: int | None
    id_player_2: int | None
    players: list[str] = []
    data: str | None
    saved_at: datetime
    is_crash: bool = False
    id_base_save: int | None = None