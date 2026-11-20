"""SQL entity representing a player."""

from sqlalchemy import BigInteger
from sqlmodel import Field, SQLModel


class Player(SQLModel, table=True):
    """Base user associated with the ``player1`` and ``player2`` fields.

    Attributes:
        id (int | None): Automatically generated BIGINT primary key; ``None``
            before insertion.
        username (str): Unique application username.
        pw_hash (str): Secure password hash of the user.
    """

    id: int | None = Field(
        default=None, primary_key=True, sa_type=BigInteger
    )
    username: str = Field(unique=True, index=True)
    pw_hash: str
