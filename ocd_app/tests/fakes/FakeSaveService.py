from datetime import UTC, datetime, timedelta

from ocd_app.services.SaveSummary import SaveSummary
from ocd_app.shared.ISaveService import ISaveService


class FakeSaveService(ISaveService):
    """
    The saves kept in memory, for the tests: nothing is sent to the API.

    Attributes:
        saves (dict[int, tuple[SaveSummary, str]]): Every save with its JSON, by id.
        deleted (list[int]): The ids given to delete, in order.
        fail (bool): When True, every call fails like an unreachable API.
        players (tuple[str, ...]): The players given to the next saves.
    """

    def __init__(self) -> None:
        self.players: tuple[str, ...] = ("testplayer",)
        self.saves: dict[int, tuple[SaveSummary, str]] = {}
        self.deleted: list[int] = []
        self.fail = False
        self._next_id = 1
        self._clock = datetime(2026, 1, 1, tzinfo=UTC)

    def add(self, name: str, data: str = "{}") -> SaveSummary:
        """Add a save, newer than the previous ones."""
        save_id = self.save(None, name, data)
        assert save_id is not None
        return self.saves[save_id][0]

    def list_saves(self) -> list[SaveSummary]:
        if self.fail:
            return []
        return sorted((save for save, _ in self.saves.values()), key=lambda save: save.saved_at, reverse=True)

    def load(self, save_id: int) -> str | None:
        if self.fail or save_id not in self.saves:
            return None
        return self.saves[save_id][1]

    def save(self, save_id: int | None, name: str, data: str) -> int | None:
        if self.fail:
            return None
        if save_id is None:
            save_id = self._next_id
            self._next_id += 1
        self._clock += timedelta(minutes=1)
        self.saves[save_id] = (SaveSummary(save_id, name, self._clock, self.players), data)
        return save_id

    def delete(self, save_id: int) -> bool:
        self.deleted.append(save_id)
        return self.saves.pop(save_id, None) is not None
