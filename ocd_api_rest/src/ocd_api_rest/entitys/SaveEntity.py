from sqlmodel import SQLModel, Field


class Save(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    path: str | None

    player1: int | None = Field(default=None, foreign_key="player.id")
    player2: int | None = Field(default=None, foreign_key="player.id")

