"""SQL repository specific to GameScore rows."""

from typing import ClassVar

from sqlmodel import select

from ocd_api_rest.entitys.GameScoreEntity import GameScore
from ocd_api_rest.interfaces.IRepo import IRepo
from ocd_api_rest.repositorys.SqlRepository import SqlRepository


class GameScoreRepository(SqlRepository[GameScore], IRepo[GameScore,GameScore]):
    """SQL repository for ``GameScore`` records.
    
    It declares the model and the filterable fields, and converts integer
    identifier fields from their textual Pydantic representation.

    Attributes:
        _FIELD_NAMES (set[str]): SQL fields allowed for filtering and ordering.
    """
    
    _FIELD_NAMES: ClassVar = {"id", "score", "date", "player1", "player2"}


    @property
    def model(self) -> type[GameScore]:
        """Returns the SQLModel managed by this repository.
        
        Returns:
            type[GameScore]: ``GameScore`` class associated with rows in this table.
        """
        return GameScore

    async def get(self, id: int) -> GameScore | None:
        """Searches for a GameScore by primary key.
        
        Args:
            id (int): SQL identifier to retrieve.

        Returns:
            GameScore | None: Found row, or ``None`` if it does not exist.
        """
        statement = select(GameScore).where(GameScore.id == id)
        results = self.session.exec(statement)
        return results.first()

    async def create(self, data: GameScore) -> GameScore:
        """Inserts a new GameScore and reloads its generated identifier.
        
        Args:
            data (GameScore): Metadata to insert.

        Returns:
            GameScore: Inserted row with its generated identifier.
        """
        self.session.add(data)
        self.session.commit()
        self.session.refresh(data)
        return data

    def _convert_filter_value(self, key: str, value: str) -> str | int | None:
        """Converts numeric filter fields before building the SQL query.

        Args:
            key (str): Name of the filtered field.
            value (str): Textual value received in the filter.

        Returns:
            str | int: Integer for ``id``, ``player1``, and ``player2``;
                text otherwise.

        Raises:
            ValueError: If an expected numeric value is not an integer.
        """
        if key == "player2" and value.lower() in {"null", "none", ""}:
            return None
        if key in {"id", "player1", "player2"}:
            try:
                return int(value)
            except ValueError as error:
                raise ValueError(
                    f"Invalid integer value for GameSave field '{key}'"
                ) from error
        return value

    async def update(self, id: int, data: GameScore) -> GameScore:
        """Updates the persistent fields of an existing GameScore.

        Args:
            id (int): Identifier of the row to update.
            data (GameScore): Values that replace the persistent fields.

        Returns:
            GameScore: Updated SQL row.

        Raises:
            ValueError: If no row matches ``id``.
        """
        save = await self.get(id)
        if save is None:
            raise ValueError(f"Save with id {id} not found")

        save.score = data.score
        save.date = data.date
        save.player1 = data.id_player_1
        save.player2 = data.id_player_2
        self.session.commit()
        self.session.refresh(save)
        return save

    async def delete(self, id: int) -> bool:
        """Deletes a SQL GameScore if it exists.

        Args:
            id (int): Identifier of the row to delete.

        Returns:
            bool: ``True`` if a row was deleted, otherwise ``False``.
        """
        save = await self.get(id)
        if save is None:
            return False

        self.session.delete(save)
        self.session.commit()
        return True
    