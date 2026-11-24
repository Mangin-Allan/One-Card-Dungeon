"""Keep the saved games of the logged player."""

from abc import ABC, abstractmethod
from typing import ClassVar

from ocd_app.services.SaveSummary import SaveSummary


class ISaveService(ABC):
    """
    The saved games of the logged player, through one shared instance.

    Methods:
        instance(cls) -> ISaveService:
            The shared service.
        list_saves(self) -> list[SaveSummary]:
            The saves of the player, newest first.
        load(self, save_id: int) -> str | None:
            The JSON of a save.
        save(self, save_id: int | None, name: str, data: str) -> int | None:
            Create or replace a save.
        save_crash(self, crash_id: int | None, base_id: int | None, name: str, data: str) -> int | None:
            Create or replace the crash copy of a game (autosave).
        delete(self, save_id: int) -> bool:
            Delete a save.
    """

    _instance: ClassVar["ISaveService | None"] = None

    @classmethod
    def instance(cls) -> "ISaveService":
        """
        Get the shared service, created on the first call.

        Returns:
            ISaveService: The shared service, using the session of the shared auth service.
        """
        if ISaveService._instance is None:
            from ocd_app.services.HttpSaveService import HttpSaveService
            from ocd_app.shared.IAuthService import IAuthService

            ISaveService._instance = HttpSaveService(IAuthService.instance())
        return ISaveService._instance

    @abstractmethod
    def list_saves(self) -> list[SaveSummary]:
        """
        The saves of the logged player.

        Returns:
            list[SaveSummary]: The saves, newest first; empty if the API can't be reached.
        """

    @abstractmethod
    def load(self, save_id: int) -> str | None:
        """
        Read the content of a save.

        Args:
            save_id (int): The identifier of the save.

        Returns:
            str | None: The JSON of the saved game, or None if it can't be read.
        """

    @abstractmethod
    def save(self, save_id: int | None, name: str, data: str) -> int | None:
        """
        Create a save, or replace it when the game was already saved.

        The partner of the session, if any, is the second player of the save.

        Args:
            save_id (int | None): The save of this game, None the first time.
            name (str): The identifier of the game.
            data (str): The JSON of the game.

        Returns:
            int | None: The identifier of the save, or None if it failed.
        """

    @abstractmethod
    def save_crash(self, crash_id: int | None, base_id: int | None, name: str, data: str) -> int | None:
        """
        Create or replace the crash copy of a game, kept by its autosave.

        A game has one crash copy at most: the copy of a save which already has one replaces it.

        Args:
            crash_id (int | None): The crash copy of this game, None until it is written.
            base_id (int | None): The save the game was loaded from, None for a game never saved.
            name (str): The identifier of the game.
            data (str): The JSON of the game.

        Returns:
            int | None: The identifier of the crash copy, or None if it failed.
        """

    @abstractmethod
    def delete(self, save_id: int) -> bool:
        """
        Delete a save.

        Args:
            save_id (int): The identifier of the save.

        Returns:
            bool: True if the save was deleted.
        """
