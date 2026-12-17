"""Input DTO used to register or log in a player."""

from pydantic import BaseModel, Field


class UserAuthDTOIn(BaseModel):
    """Credentials sent by the client.

    Attributes:
        username (str): Unique player name. ``_`` is forbidden because it
            separates player names in save file paths.
        password (str): Plain password, hashed before storage.
    """

    username: str = Field(min_length=1, pattern=r"^[^_]+$")
    password: str = Field(min_length=1)
