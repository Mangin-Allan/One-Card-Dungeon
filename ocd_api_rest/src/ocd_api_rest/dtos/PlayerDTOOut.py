"""Output DTO used to represent a player in API responses."""

from pydantic import BaseModel


class PlayerDTOOut(BaseModel):
    """Public representation of a player, without the password hash.

    Attributes:
        id (int): Generated numeric identifier of the player.
        username (str): Unique player name.
    """

    id: int
    username: str
