"""Application service linking SQL saves to file storage."""

from datetime import UTC, datetime, timedelta

from ocd_api_rest.dtos.SaveDTOIn import SaveDTOIn
from ocd_api_rest.dtos.SaveDTOOut import SaveDTOOut
from ocd_api_rest.entitys.FileEntity import FileEntity
from ocd_api_rest.entitys.SaveEntity import Save
from ocd_api_rest.interfaces.AbcService import AbcService
from ocd_api_rest.repositorys.FileRepository import FileRepository
from ocd_api_rest.repositorys.SaveRepository import SaveRepository
from ocd_api_rest.repositorys.UserAuthRepository import UserAuthRepository
from ocd_api_rest.shared.FilterOption import FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage


class SaveService(AbcService[SaveDTOIn,SaveDTOOut,Save]):
    """Coordinates the SQL metadata repository and S3 content repository.

    Attributes:
        _saveRepository (SaveRepository): SQL repository containing save metadata.
        _fileRepositry (FileRepository): S3 repository containing save content.
        _userRepository (UserAuthRepository): SQL repository used to read
            player names for file paths.
    """

    def __init__(
        self,
        save_repository: SaveRepository | None = None,
        file_repository: FileRepository | None = None,
        user_repository: UserAuthRepository | None = None,
    ) -> None:
        """Injects repositories or uses their default implementations.

        Args:
            save_repository (SaveRepository | None): Injectable SQL repository; creates a ``SaveRepository``
                by default when no repository is provided.
            file_repository (FileRepository | None): Injectable S3 repository; creates a ``FileRepository``
                by default when no repository is provided.
            user_repository (UserAuthRepository | None): Injectable player repository; creates a
                ``UserAuthRepository`` by default when no repository is provided.

        Returns:
            None: The service instance is initialized without a return value.
        """
        self._saveRepository = (
            save_repository if save_repository is not None else SaveRepository()
        )
        self._fileRepositry = (
            file_repository if file_repository is not None else FileRepository()
        )
        self._userRepository = (
            user_repository if user_repository is not None else UserAuthRepository()
        )

    async def _player_names(
        self, id_player_1: int | None, id_player_2: int | None
    ) -> list[str]:
        """Returns the usernames of the save players, skipping absent ones.

        Args:
            id_player_1 (int | None): Identifier of the first player.
            id_player_2 (int | None): Identifier of the second player.

        Returns:
            list[str]: Usernames in player order.

        Raises:
            ValueError: If a player does not exist.
        """
        names: list[str] = []
        for player_id in (id_player_1, id_player_2):
            if player_id is None:
                continue
            player = await self._userRepository.get(player_id)
            if player is None:
                raise ValueError(f"Player {player_id} doesn't existe")
            names.append(player.username)
        return names

    @staticmethod
    def _build_path(names: list[str], id: int, is_crash: bool = False) -> str:
        """Builds the S3 path ``saves/<id_player_1>_<id_player_2>_<id>.json``.

        Args:
            names (list[str]): Usernames of the players, e.g. ``["alice"]``
                for a solo save, which gives ``saves/alice_7.json``.
            id (int): Save identifier.
            is_crash (bool): ``True`` for a crash save, whose file starts with
                ``crash_``: ``saves/crash_alice_8.json``.

        Returns:
            str: Path of the save file in the bucket.
        """
        prefix = ["crash"] if is_crash else []
        return "saves/" + "_".join([*prefix, *names, str(id)]) + ".json"

    @staticmethod
    def _to_dto(save: Save, players: list[str], data: str | None = None) -> SaveDTOOut:
        """Builds the public representation of a SQL save.

        Args:
            save (Save): Persisted save, with its identifier.
            players (list[str]): Usernames of the save players, in player order.
            data (str | None): File content, or ``None`` when it is not read.

        Returns:
            SaveDTOOut: The DTO sent to the client.

        Raises:
            RuntimeError: If the save has no identifier.
        """
        if save.id is None:
            raise RuntimeError(f"The id of the save {save.name} is None")
        return SaveDTOOut(
            id=save.id,
            name=save.name,
            id_player_1=save.id_player_1,
            id_player_2=save.id_player_2,
            players=players,
            saved_at=save.saved_at,
            is_crash=save.is_crash,
            id_base_save=save.id_base_save,
            data=data,
        )

    async def players_of(self, id: int) -> tuple[int | None, int | None] | None:
        """Reads the players of a save from SQL only, without its file.

        Args:
            id (int): Save identifier.

        Returns:
            tuple[int | None, int | None] | None: ``(id_player_1, id_player_2)``, or
                ``None`` if the save does not exist.
        """
        save = await self._saveRepository.get(id)
        if save is None:
            return None
        return (save.id_player_1, save.id_player_2)

    async def get(self, id: int) -> SaveDTOOut | None:
        """Loads metadata and associated content from S3.

        Args:
            id (int): Save identifier.

        Returns:
            SaveDTOOut | None: Complete DTO, or ``None`` if the SQL save is absent.

        Raises:
            RuntimeError: If the S3 path is absent or the identifier is missing.
            FileNotFoundError: If metadata exists but the file does not.
        """
        save = await self._saveRepository.get(id)
        if save is None:
            return None
        if save.path is None:
            raise RuntimeError(f"Save {id} have no path")
        
        file = await self._fileRepositry.get(save.path)
        if file is None:
            raise FileNotFoundError(f"The entry {id} named {save.path} was found in the database but not in the file server")

        return self._to_dto(save, await self._player_names(save.id_player_1, save.id_player_2), file.data)

    
    async def getAll(self, filters: FilterOption) -> ResponcePage[SaveDTOOut]:
        """Lists metadata without downloading every file's content.

        Args:
            filters (FilterOption): Filters, ordering, and pagination sent to the SQL repository.

        Returns:
            ResponcePage[SaveDTOOut]: DTO page containing metadata without
                the ``data`` field.

        Raises:
            RuntimeError: If a returned row has a null identifier.
        """
        saves = await self._saveRepository.getAll(filters)
        # One lookup per player of the page, not per save: the same players come back often.
        usernames: dict[int, str] = {}
        for player_id in {p for save in saves.data for p in (save.id_player_1, save.id_player_2) if p is not None}:
            player = await self._userRepository.get(player_id)
            if player is not None:
                usernames[player_id] = player.username

        return ResponcePage[SaveDTOOut](
            page=saves.page,
            total_page=saves.total_page,
            data=[
                self._to_dto(save, [usernames[p] for p in (save.id_player_1, save.id_player_2) if p in usernames])
                for save in saves.data
            ],
        )

    async def create(self, data: SaveDTOIn) -> SaveDTOOut:
        """Creates the SQL row, then its S3 file, and updates its path.

        A game has one crash save at most: the crash save of a save that already
        has one replaces it instead of making a second one.

        Args:
            data (SaveDTOIn): Name, associated players, and save content.

        Returns:
            SaveDTOOut: Created save metadata, with ``data=None``.

        Raises:
            ValueError: If a player does not exist.
            RuntimeError: If SQL or S3 does not return the expected identifier.
        """
        if data.is_crash and data.id_base_save is not None:
            crash = await self._saveRepository.get_crash_of(data.id_base_save)
            if crash is not None and crash.id is not None:
                return await self.update(crash.id, data)

        names = await self._player_names(data.id_player_1, data.id_player_2)
        save = Save(
            name=data.name,
            id_player_1=data.id_player_1,
            id_player_2=data.id_player_2,
            is_crash=data.is_crash,
            id_base_save=data.id_base_save,
            path=None
        )

        save = await self._saveRepository.create(save)
        if save.id is None:
                raise RuntimeError(f"The id of the save {save.name} is None")
        
        file = await self._fileRepositry.create(FileEntity(
            path=self._build_path(names, save.id, data.is_crash),
            data=data.data
        ))

        save.path = file.path
        return self._to_dto(await self._saveRepository.update(save.id, save), names)
        



    
    async def update(self, id: int, data: SaveDTOIn) -> SaveDTOOut:
        """Updates the existing file and corresponding metadata.

        Args:
            id (int): Identifier of the save to update.
            data (SaveDTOIn): New metadata and content.

        Returns:
            SaveDTOOut: Updated metadata, with ``data=None``.

        Raises:
            ValueError: If no metadata matches the identifier, or if a
                player does not exist.
            RuntimeError: If the path or identifier is absent.
        """
        save = await self._saveRepository.get(id)
        if save is None:
            raise ValueError(f"Save {id} doesn't existe")
        if save.path is None:
            raise RuntimeError(f"Save {id} have no path")
        
        names = await self._player_names(data.id_player_1, data.id_player_2)
        path = self._build_path(names, id, data.is_crash)
        if path == save.path:
            await self._fileRepositry.update(save.path, FileEntity(
                path=save.path,
                data=data.data
            ))
        else:
            # Players or kind (crash or not) changed: the file name must follow them.
            file = await self._fileRepositry.create(FileEntity(
                path=path,
                data=data.data
            ))
            await self._fileRepositry.delete(save.path)
            save.path = file.path

        save.name = data.name
        save.id_player_1 = data.id_player_1
        save.id_player_2 = data.id_player_2
        save.is_crash = data.is_crash
        save.id_base_save = data.id_base_save
        save.saved_at = datetime.now(UTC)
        return self._to_dto(await self._saveRepository.update(id, save), names)
        
    
    async def delete(self, id: int) -> bool:
        """Deletes the S3 file before the associated SQL metadata.

        Args:
            id (int): Identifier of the save to delete.

        Returns:
            bool: ``True`` if the file and SQL row were deleted.

        Returns ``False`` and keeps the SQL row when the file can't be deleted
        (e.g. it is already missing from the file server).

        Raises:
            ValueError: If no metadata matches the identifier.
            RuntimeError: If the path is absent.
        """
        save = await self._saveRepository.get(id)
        if save is None:
            raise ValueError(f"Save {id} doesn't existe")
        if save.path is None:
            raise RuntimeError(f"Save {id} have no path")
        
        if not await self._fileRepositry.delete(save.path):
            return False
        return await self._saveRepository.delete(id)

    async def delete_for_player(self, player_id: int) -> None:
        """Deletes every save associated with a player, including shared saves."""
        saves = await self._saveRepository.get_for_player(player_id)
        for save in saves:
            if save.id is None:
                raise RuntimeError("Cannot delete a save without an identifier")
            if not await self.delete(save.id):
                raise RuntimeError(f"Could not delete save {save.id} from storage")

    async def purge_crashes(self, max_age: timedelta) -> int:
        """Deletes the crash saves older than ``max_age``, file and SQL row.

        A crash save is only kept for the player to resume a crashed game: an old one
        is never resumed and would fill the file server.

        Args:
            max_age (timedelta): Age from which a crash save is deleted.

        Returns:
            int: Number of crash saves deleted.
        """
        crashes = await self._saveRepository.get_crashes_before(datetime.now(UTC) - max_age)
        deleted = 0
        for crash in crashes:
            if crash.id is None:
                continue
            if crash.path is not None:
                # False means the file is already gone: the row is deleted anyway.
                await self._fileRepositry.delete(crash.path)
            if await self._saveRepository.delete(crash.id):
                deleted += 1
        return deleted
