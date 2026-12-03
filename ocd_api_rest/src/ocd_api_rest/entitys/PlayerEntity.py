"""SQL entity representing a player."""

from sqlalchemy import BigInteger
from sqlmodel import Field, SQLModel


class Player(SQLModel, table=True):
    """Base user associated with the ``id_player_1`` and ``id_player_2`` fields.

    Attributes:
        id (int | None): Automatically generated BIGINT primary key; ``None``
            before insertion.
        username (str): Unique application username.
        pwd_hash (str): Secure password hash of the user.
        is_admin (bool): Whether the player may manage accounts.
    """

    id: int | None = Field(
        default=None, primary_key=True, sa_type=BigInteger
    )
    username: str = Field(unique=True, index=True)
    pwd_hash: str
    is_admin: bool = Field(default=False)
