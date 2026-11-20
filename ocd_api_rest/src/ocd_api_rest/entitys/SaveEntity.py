"""SQL entity representing save metadata."""

from sqlalchemy import BigInteger
from sqlmodel import Field, SQLModel


class Save(SQLModel, table=True):
    """SQLModel row stored in the ``save`` table.

    Attributes:
        id (int | None): Automatically generated primary key; ``None`` before insertion.
        name (str): Save name.
        path (str | None): Object path in S3 storage, or ``None`` before creation.
        player1 (int | None): Optional identifier of the associated first player.
        player2 (int | None): Optional identifier of the associated second player.
    """

    id: int | None = Field(default=None, primary_key=True)
    name: str
    path: str | None

    player1: int | None = Field(
        default=None, foreign_key="player.id", sa_type=BigInteger
    )
    player2: int | None = Field(
        default=None, foreign_key="player.id", sa_type=BigInteger
    )
