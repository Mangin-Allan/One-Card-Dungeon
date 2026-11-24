"""SQL repository specific to save rows."""

from typing import ClassVar

from ocd_api_rest.entitys.SaveEntity import Save
from ocd_api_rest.interfaces.IRepo import IRepo
from ocd_api_rest.repositorys.SqlRepository import SqlRepository
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import select


class SaveRepository(SqlRepository[Save], IRepo[Save,Save]):
    """SQL repository for ``Save`` records.

    It declares the model and the filterable fields, and converts integer
    identifier fields from their textual Pydantic representation.

    Attributes:
        _FIELD_NAMES (set[str]): SQL fields allowed for filtering and ordering.
    """

    _FIELD_NAMES: ClassVar = {"id", "name", "path", "id_player_1", "id_player_2", "saved_at"}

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
            str | int: Integer for ``id``, ``id_player_1``, and ``id_player_2``;
                text otherwise.

        Raises:
            ValueError: If an expected numeric value is not an integer.
        """
        if key in {"id", "id_player_1", "id_player_2"}:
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
