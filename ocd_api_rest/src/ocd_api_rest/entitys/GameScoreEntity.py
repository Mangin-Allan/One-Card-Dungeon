from datetime import datetime

from sqlmodel import Field, SQLModel


class GameScore(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    score: int
    date: datetime

    id_player_1: int | None = Field(default=None, foreign_key="player.id")
    id_player_2: int | None = Field(default=None, foreign_key="player.id")