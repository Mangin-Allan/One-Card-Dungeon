"""SQL repository specific to player rows."""

from typing import ClassVar

from ocd_api_rest.entitys.PlayerEntity import Player
from ocd_api_rest.interfaces.IRepo import IRepo
from ocd_api_rest.repositorys.SqlRepository import SqlRepository
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import select


class UserAuthRepository(SqlRepository[Player], IRepo[Player, Player]):
    """SQL repository for ``Player`` records used by authentication.

    Attributes:
        _FIELD_NAMES (set[str]): SQL fields allowed for filtering and ordering.
            ``pwd_hash`` is excluded on purpose.
    """

    _FIELD_NAMES: ClassVar = {"id", "username"}

    @property
    def model(self) -> type[Player]:
        """Returns the SQLModel managed by this repository.

        Returns:
            type[Player]: ``Player`` class associated with rows in this table.
        """
        return Player

    async def get(self, id: int) -> Player | None:
        """Searches for a player by primary key.

        Args:
            id (int): SQL identifier to retrieve.

        Returns:
            Player | None: Found row, or ``None`` if it does not exist.
        """
        statement = select(Player).where(Player.id == id)

        try:
            return self.session.exec(statement).first()
        except SQLAlchemyError:
            self.session.rollback()
            raise

    async def get_by_username(self, username: str) -> Player | None:
        """Searches for a player by username.

        Args:
            username (str): Unique player name.

        Returns:
            Player | None: Found row, or ``None`` if it does not exist.
        """
        statement = select(Player).where(Player.username == username)
        try:
            return self.session.exec(statement).first()
        except SQLAlchemyError:
            self.session.rollback()
            raise

    async def get_all_players(self) -> list[Player]:
        """Returns every player, ordered by username for the admin screen."""
        try:
            return list(self.session.exec(select(Player).order_by(Player.username)).all())
        except SQLAlchemyError:
            self.session.rollback()
            raise

    async def create(self, data: Player) -> Player:
        """Inserts a new player and reloads its generated identifier.

        Args:
            data (Player): Player to insert.

        Returns:
            Player: Inserted row with its generated identifier.
        """
        try:
            self.session.add(data)
            self.session.commit()
            self.session.refresh(data)
        except SQLAlchemyError:
            self.session.rollback()
            raise
        return data

    def _convert_filter_value(self, key: str, value: str) -> str | int:
        """Converts the numeric ``id`` filter before building the SQL query.

        Args:
            key (str): Name of the filtered field.
            value (str): Textual value received in the filter.

        Returns:
            str | int: Integer for ``id``; text otherwise.

        Raises:
            ValueError: If ``id`` is not an integer.
        """
        if key == "id":
            try:
                return int(value)
            except ValueError as error:
                raise ValueError(
                    f"Invalid integer value for Player field '{key}'"
                ) from error
        return value

    async def update(self, id: int, data: Player) -> Player:
        """Updates the username and password hash of a player.

        Args:
            id (int): Identifier of the row to update.
            data (Player): Values that replace the persistent fields.

        Returns:
            Player: Updated SQL row.

        Raises:
            ValueError: If no row matches ``id``.
        """
        player = await self.get(id)
        if player is None:
            raise ValueError(f"Player with id {id} not found")

        player.username = data.username
        player.pwd_hash = data.pwd_hash
        player.is_admin = data.is_admin
        try:
            self.session.commit()
            self.session.refresh(player)
        except SQLAlchemyError:
            self.session.rollback()
            raise
        return player

    async def delete(self, id: int) -> bool:
        """Deletes a player if it exists.

        Args:
            id (int): Identifier of the row to delete.

        Returns:
            bool: ``True`` if a row was deleted, otherwise ``False``.
        """
        player = await self.get(id)
        if player is None:
            return False

        try:
            self.session.delete(player)
            self.session.commit()
        except SQLAlchemyError:
            self.session.rollback()
            raise
        return True
