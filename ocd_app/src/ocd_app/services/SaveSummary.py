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
    """

    id: int
    name: str
    saved_at: datetime
