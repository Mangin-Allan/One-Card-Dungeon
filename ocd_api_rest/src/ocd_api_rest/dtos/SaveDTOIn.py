"""Input DTO used to create or update a save."""

from pydantic import BaseModel


class SaveDTOIn(BaseModel):
    """Data received from the client when writing a save.

    Attributes:
        name (str): Human-readable save name.
        id_player_1 (int | None): Optional identifier of the first player.
        id_player_2 (int | None): Optional identifier of the second player.
        data (str): Textual JSON content of the save.
        is_crash (bool): ``True`` for the autosave copy of a game (``crash_`` file).
        id_base_save (int | None): For a crash save, the save the game was loaded from.
    """

    name: str
    id_player_1: int | None = None
    id_player_2: int | None = None
    data: str
    is_crash: bool = False
    id_base_save: int | None = None