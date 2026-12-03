"""SQL repository specific to save rows."""

from datetime import datetime
from typing import ClassVar

from ocd_api_rest.entitys.SaveEntity import Save
from ocd_api_rest.repositorys.SqlRepository import SqlRepository
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import col, or_, select


class SaveRepository(SqlRepository[Save]):
    """SQL repository for ``Save`` records.

    It declares the model and the filterable fields, and converts integer
    identifier fields from their textual Pydantic representation.

    Attributes:
        _FIELD_NAMES (set[str]): SQL fields allowed for filtering and ordering.
    """

    _FIELD_NAMES: ClassVar = {
        "id", "name", "path", "id_player_1", "id_player_2", "saved_at", "is_crash", "id_base_save"
    }

    @property
    def model(self) -> type[Save]:
        """Returns the SQLModel managed by this repository.

        Returns:
            type[Save]: ``Save`` class associated with rows in this table.
        """
        return Save

    async def get(self, id: int) -> Save | None:
        """Searches for a save by primary key.

        Args:
            id (int): SQL identifier to retrieve.

        Returns:
            Save | None: Found row, or ``None`` if it does not exist.
        """
        statement = select(Save).where(Save.id == id)
        try:
            results = self.session.exec(statement)
        except SQLAlchemyError:
            self.session.rollback()
            raise
        return results.first()

    async def get_for_player(self, player_id: int) -> list[Save]:
        """Returns every save where the player is either participant."""
        statement = select(Save).where(
            or_(Save.id_player_1 == player_id, Save.id_player_2 == player_id)
        )
        try:
            return list(self.session.exec(statement).all())
        except SQLAlchemyError:
            self.session.rollback()
            raise

    async def get_crash_of(self, id_base_save: int) -> Save | None:
        """Searches for the crash save of a save (a game has one crash save at most).

        Args:
            id_base_save (int): Identifier of the save the game was loaded from.

        Returns:
            Save | None: The crash save, or ``None`` if the game has none.
        """
        statement = select(Save).where(col(Save.is_crash).is_(True), Save.id_base_save == id_base_save)
        try:
            results = self.session.exec(statement)
        except SQLAlchemyError:
            self.session.rollback()
            raise
        return results.first()

    async def get_crashes_before(self, limit: datetime) -> list[Save]:
        """Lists the crash saves last written before a date.

        Args:
            limit (datetime): Crash saves written strictly before this date are returned.

        Returns:
            list[Save]: The old crash saves.
        """
        statement = select(Save).where(col(Save.is_crash).is_(True), col(Save.saved_at) < limit)
        try:
            results = self.session.exec(statement)
        except SQLAlchemyError:
            self.session.rollback()
            raise
        return list(results.all())

    async def create(self, data: Save) -> Save:
        """Inserts a new save and reloads its generated identifier.

        Args:
            data (Save): Metadata to insert.

        Returns:
            Save: Inserted row with its generated identifier.
        """
        self.session.add(data)
        self.session.commit()
        self.session.refresh(data)
        return data

    def _convert_filter_value(self, key: str, value: str) -> str | int:
        """Converts numeric filter fields before building the SQL query.

        Args:
            key (str): Name of the filtered field.
            value (str): Textual value received in the filter.

        Returns:
            str | int: Integer for ``id``, ``id_player_1``, ``id_player_2`` and
                ``id_base_save``; boolean for ``is_crash`` (``"true"``/``"false"``); text otherwise.

        Raises:
            ValueError: If an expected numeric or boolean value is not valid.
        """
        if key == "is_crash":
            if value not in {"true", "false"}:
                raise ValueError("Invalid boolean value for Save field 'is_crash'")
            return value == "true"
        if key in {"id", "id_player_1", "id_player_2", "id_base_save"}:
            try:
                return int(value)
            except ValueError as error:
                raise ValueError(
                    f"Invalid integer value for Save field '{key}'"
                ) from error
        return value

    async def update(self, id: int, data: Save) -> Save:
        """Updates the persistent fields of an existing save.

        Args:
            id (int): Identifier of the row to update.
            data (Save): Values that replace the persistent fields.

        Returns:
            Save: Updated SQL row.

        Raises:
            ValueError: If no row matches ``id``.
        """
        save = await self.get(id)
        if save is None:
            raise ValueError(f"Save with id {id} not found")

        save.name = data.name
        save.path = data.path
        save.id_player_1 = data.id_player_1
        save.id_player_2 = data.id_player_2
        save.saved_at = data.saved_at
        save.is_crash = data.is_crash
        save.id_base_save = data.id_base_save
        try:
            self.session.commit()
            self.session.refresh(save)
        except SQLAlchemyError:
            self.session.rollback()
            raise
        return save

    async def delete(self, id: int) -> bool:
        """Deletes a SQL save if it exists.

        Args:
            id (int): Identifier of the row to delete.

        Returns:
            bool: ``True`` if a row was deleted, otherwise ``False``.
        """
        save = await self.get(id)
        if save is None:
            return False
        try:
            self.session.delete(save)
            self.session.commit()
        except SQLAlchemyError:
            self.session.rollback()
            raise
        return True
