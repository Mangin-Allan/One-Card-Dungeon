"""Input DTO used to create or update a game score."""

from datetime import datetime

from pydantic import BaseModel


class GameScoreDTOIn(BaseModel):
    """Data received from the client when writing a save.
    
    Attributes:
        score (int): Score of the game.
        date (datetime): The time when the score was calculated.
        player1 (int | None): Optional identifier of the first player.
        player2 (int | None): Optional identifier of the second player.
    """
    score: int
    date: datetime

    player1: int | None = None
    player2: int | None = None