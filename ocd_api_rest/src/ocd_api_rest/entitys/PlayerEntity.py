"""SQL entity representing a player."""

from sqlmodel import Field, SQLModel


class Player(SQLModel, table=True):
    """Base user associated with the ``player1`` and ``player2`` fields.

    Attributes:
        id (int | None): Automatically generated primary key; ``None`` before insertion.
        username (str): Unique application username.
        pw_hash (str): Secure password hash of the user.
    """

    id: int | None = Field(default=None, primary_key=True)
    username: str
    pw_hash: str
