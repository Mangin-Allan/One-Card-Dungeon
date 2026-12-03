"""Input DTO used by administrators to change a player's role."""

from pydantic import BaseModel


class AdminRoleDTOIn(BaseModel):
    """Whether the target account should have administrator privileges."""

    is_admin: bool
