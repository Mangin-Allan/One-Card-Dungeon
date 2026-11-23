"""SQL entity representing save metadata."""

from datetime import UTC, datetime

from sqlalchemy import BigInteger, DateTime
from sqlmodel import Field, SQLModel


class Save(SQLModel, table=True):
    """SQLModel row stored in the ``save`` table.

    Attributes:
        id (int | None): Automatically generated primary key; ``None`` before insertion.
        name (str): Save name.
        path (str | None): Object path in S3 storage, or ``None`` before creation.
        id_player_1 (int | None): Optional identifier of the associated first player.
        id_player_2 (int | None): Optional identifier of the associated second player.
        saved_at (datetime): Time of the last write of the save, in UTC.
    """

    id: int | None = Field(default=None, primary_key=True)
    name: str
    path: str | None

    id_player_1: int | None = Field(
        default=None, foreign_key="player.id", sa_type=BigInteger
    )
    id_player_2: int | None = Field(
        default=None, foreign_key="player.id", sa_type=BigInteger
    )
    saved_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC), sa_type=DateTime(timezone=True)
    )
