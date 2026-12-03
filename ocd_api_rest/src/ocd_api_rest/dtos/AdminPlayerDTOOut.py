"""Output DTO for the admin-only player list."""

from pydantic import BaseModel


class AdminPlayerDTOOut(BaseModel):
    """Public player fields shown to administrators."""

    id: int
    username: str
    is_admin: bool
