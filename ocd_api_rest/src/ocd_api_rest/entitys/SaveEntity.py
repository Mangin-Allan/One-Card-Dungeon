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
        is_crash (bool): ``True`` for the copy of a game kept by the autosave, which is
            left when the game crashes; ``False`` for a save made by the player.
        id_base_save (int | None): For a crash save, the save the game was loaded from
            (``None`` for a game never saved); the link is cleared if that save is deleted.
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
    is_crash: bool = False
    id_base_save: int | None = Field(
        default=None, foreign_key="save.id", ondelete="SET NULL"
    )
