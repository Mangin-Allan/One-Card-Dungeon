"""Output DTO used to represent a game score in API responses."""

from datetime import datetime

from pydantic import BaseModel


class GameScoreDTOOut(BaseModel):
    """Public representation of a game score.

    Attributes:
    id (int): Generated numeric identifier of the game score.
        score (int): Score of the game.
        date (datetime): The time when the score was calculated.
        player1 (int | None): Optional identifier of the first player.
        player2 (int | None): Optional identifier of the second player.
    """
    id: int
    score: int
    date: datetime

    player1: int | None = None
    player2: int | None = None