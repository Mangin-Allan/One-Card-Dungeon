from collections.abc import Callable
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
        on_save_crash (Callable[[], None] | None): Called when a crash copy is written.
    """

    def __init__(self) -> None:
        self.players: tuple[str, ...] = ("testplayer",)
        self.saves: dict[int, tuple[SaveSummary, str]] = {}
        self.deleted: list[int] = []
        self.fail = False
        self.on_save_crash: Callable[[], None] | None = None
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

    def save_crash(self, crash_id: int | None, base_id: int | None, name: str, data: str) -> int | None:
        if self.on_save_crash is not None:
            self.on_save_crash()
        if self.fail:
            return None
        if crash_id is None:
            # One crash copy per save, as in the API.
            crash_id = next(
                (id for id, (save, _) in self.saves.items() if save.is_crash and base_id is not None and save.base_id == base_id),
                None,
            )
        if crash_id is None:
            crash_id = self._next_id
            self._next_id += 1
        self._clock += timedelta(minutes=1)
        self.saves[crash_id] = (SaveSummary(crash_id, name, self._clock, self.players, True, base_id), data)
        return crash_id

    @property
    def crash_copies(self) -> list[SaveSummary]:
        """The crash copies kept."""
        return [save for save, _ in self.saves.values() if save.is_crash]

    def delete(self, save_id: int) -> bool:
        self.deleted.append(save_id)
        return self.saves.pop(save_id, None) is not None
