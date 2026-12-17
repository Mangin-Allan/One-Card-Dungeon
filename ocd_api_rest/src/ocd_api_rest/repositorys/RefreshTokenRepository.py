"""SQL repository specific to refresh token rows."""

from ocd_api_rest.entitys.RefreshTokenEntity import RefreshToken
from ocd_api_rest.shared.SqlEngine import SqlEngine
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, col, delete, select


class RefreshTokenRepository:
    """SQL repository for the ``RefreshToken`` rows of the logged players.

    Attributes:
        session (Session): SQLModel session used for the queries.
    """

    def __init__(self, session: Session | None = None) -> None:
        """Uses the given session, or the shared one of ``SqlEngine``.

        Args:
            session (Session | None): Injected SQLModel session for tests, or
                ``None`` to obtain the one from ``SqlEngine``.
        """
        self.session = session if session is not None else SqlEngine.getSession()

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        """Searches for a refresh token by the hash of its value.

        Args:
            token_hash (str): SHA-256 hash of the token.

        Returns:
            RefreshToken | None: Found row, or ``None`` if it does not exist.
        """
        statement = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        try:
            return self.session.exec(statement).first()
        except SQLAlchemyError:
            self.session.rollback()
            raise

    async def create(self, data: RefreshToken) -> RefreshToken:
        """Inserts a new refresh token.

        Args:
            data (RefreshToken): Token row to insert.

        Returns:
            RefreshToken: Inserted row with its generated identifier.
        """
        try:
            self.session.add(data)
            self.session.commit()
            self.session.refresh(data)
        except SQLAlchemyError:
            self.session.rollback()
            raise
        return data

    async def delete(self, data: RefreshToken) -> None:
        """Deletes a refresh token: it can no longer be used.

        Args:
            data (RefreshToken): Row to delete.
        """
        try:
            self.session.delete(data)
            self.session.commit()
        except SQLAlchemyError:
            self.session.rollback()
            raise

    async def delete_for_player(self, player_id: int) -> None:
        """Revokes every refresh token belonging to a player."""
        try:
            self.session.exec(
                delete(RefreshToken).where(col(RefreshToken.id_player) == player_id)
            )
            self.session.commit()
        except SQLAlchemyError:
            self.session.rollback()
            raise
