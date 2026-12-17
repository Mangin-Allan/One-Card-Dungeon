"""Input DTO used by administrators to set a player's password."""

from pydantic import BaseModel, Field


class AdminPasswordDTOIn(BaseModel):
    """A new plain password, hashed before it is stored."""

    password: str = Field(min_length=1)
