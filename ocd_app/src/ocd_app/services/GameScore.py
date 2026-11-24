"""A public game score returned by the REST API."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class GameScore:
    """The persisted data for one completed game."""

    id: int
    score: int
    date: datetime
    player1: int
    player2: int | None
