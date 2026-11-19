from sqlmodel import select

from ocd_api_rest.entitys.SaveEntity import Save
from ocd_api_rest.interfaces.IRepo import IRepo
from ocd_api_rest.repositorys.SqlRepository import SqlRepository


class SaveRepository(SqlRepository[Save], IRepo[Save, Save]):
    """SQL repository specific to ``Save`` records.

    It declares the model and the filterable fields, and converts integer
    identifier fields from their textual Pydantic representation.
    """

    _FIELD_NAMES = {"id", "name", "path", "player1", "player2"}

    @property
    def model(self) -> type[Save]:
        return Save

    async def get(self, id: int) -> Save | None:
        statement = select(Save).where(Save.id == id)
        results = self.session.exec(statement)
        return results.first()

    async def create(self, data: Save) -> Save:
        self.session.add(data)
        self.session.commit()
        self.session.refresh(data)
        return data

    def _convert_filter_value(self, key: str, value: str) -> str | int:
        if key in {"id", "player1", "player2"}:
            try:
                return int(value)
            except ValueError as error:
                raise ValueError(
                    f"Invalid integer value for Save field '{key}'"
                ) from error
        return value

    async def update(self, id: int, data: Save) -> Save:
        save = await self.get(id)
        if save is None:
            raise ValueError(f"Save with id {id} not found")

        save.name = data.name
        save.path = data.path
        save.player1 = data.player1
        save.player2 = data.player2
        self.session.commit()
        self.session.refresh(save)
        return save

    async def delete(self, id: int) -> bool:
        save = await self.get(id)
        if save is None:
            return False

        self.session.delete(save)
        self.session.commit()
        return True
