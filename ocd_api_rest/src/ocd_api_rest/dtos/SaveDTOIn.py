"""Input DTO used to create or update a save."""

from pydantic import BaseModel


class SaveDTOIn(BaseModel):
    """Data received from the client when writing a save.

    Attributes:
        name (str): Human-readable save name.
        player1 (int | None): Optional identifier of the first player.
        player2 (int | None): Optional identifier of the second player.
        data (str): Textual JSON content of the save.
    """

    name: str
    player1: int | None = None
    player2: int | None = None
    data: str