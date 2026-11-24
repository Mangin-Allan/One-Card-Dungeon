"""SQL entity representing a refresh token."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime
from sqlmodel import Field, SQLModel


class RefreshToken(SQLModel, table=True):
    """Refresh token of a logged player, stored in the ``refreshtoken`` table.

    Only the SHA-256 hash of the token is stored: a stolen database gives no usable
    token. Deleting the row revokes the session (logout).

    Attributes:
        id (int | None): Automatically generated BIGINT primary key; ``None``
            before insertion.
        id_player (int): Identifier of the player the token was given to.
        token_hash (str): SHA-256 hash of the token, unique.
        expires_at (datetime): Time after which the token is refused, in UTC.
    """

    id: int | None = Field(default=None, primary_key=True, sa_type=BigInteger)
    id_player: int = Field(foreign_key="player.id", sa_type=BigInteger, index=True)
    token_hash: str = Field(unique=True, index=True)
    expires_at: datetime = Field(sa_type=DateTime(timezone=True))
