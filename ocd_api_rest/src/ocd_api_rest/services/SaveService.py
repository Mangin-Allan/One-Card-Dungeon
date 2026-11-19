"""Application service linking SQL saves to file storage."""

from ocd_api_rest.dtos.SaveDTOIn import SaveDTOIn
from ocd_api_rest.dtos.SaveDTOOut import SaveDTOOut
from ocd_api_rest.entitys.FileEntity import FileEntity
from ocd_api_rest.entitys.SaveEntity import Save
from ocd_api_rest.interfaces.AbcService import AbcService
from ocd_api_rest.repositorys.FileRepository import FileRepository
from ocd_api_rest.repositorys.SaveRepository import SaveRepository
from ocd_api_rest.shared.FilterOption import FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage


class SaveService(AbcService[SaveDTOIn,SaveDTOOut,Save]):
    """Coordinates the SQL metadata repository and S3 content repository.

    Attributes:
        _saveRepository (SaveRepository): SQL repository containing save metadata.
        _fileRepositry (FileRepository): S3 repository containing save content.
    """

    def __init__(
        self,
        save_repository: SaveRepository | None = None,
        file_repository: FileRepository | None = None,
    ) -> None:
        """Injects repositories or uses their default implementations.

        Args:
            save_repository (SaveRepository | None): Injectable SQL repository; creates a ``SaveRepository``
                by default when no repository is provided.
            file_repository (FileRepository | None): Injectable S3 repository; creates a ``FileRepository``
                by default when no repository is provided.

        Returns:
            None: The service instance is initialized without a return value.
        """
        self._saveRepository = (
            save_repository if save_repository is not None else SaveRepository()
        )
        self._fileRepositry = (
            file_repository if file_repository is not None else FileRepository()
        )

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

        return SaveDTOOut(
            id=id,
            name=save.name,
            player1=save.player1,
            player2=save.player2,
            data=file.data
        )

    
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

        ret: ResponcePage[SaveDTOOut] = ResponcePage(
            page = saves.page,
            total_page= saves.total_page,
            data=[]
        )

        for save in saves.data:
            if save.id is None:
                raise RuntimeError(f"The id of the save {save.name} is None")
            ret.data.append(
                SaveDTOOut(
                    id=save.id,
                    name=save.name,
                    player1=save.player1,
                    player2=save.player2,
                    data=None
                )
            )
        
        return ret

    async def create(self, data: SaveDTOIn) -> SaveDTOOut:
        """Creates the SQL row, then its S3 file, and updates its path.

        Args:
            data (SaveDTOIn): Name, associated players, and save content.

        Returns:
            SaveDTOOut: Created save metadata, with ``data=None``.

        Raises:
            RuntimeError: If SQL or S3 does not return the expected identifier.
        """
        save = Save(
            name=data.name,
            player1=data.player1,
            player2=data.player2,
            path=None
        )

        save = await self._saveRepository.create(save)
        if save.id is None:
                raise RuntimeError(f"The id of the save {save.name} is None")
        
        file = await self._fileRepositry.create(FileEntity(
            path=f"{save.id}-{save.name}",
            data=data.data
        ))

        save.path = file.path
        save = await self._saveRepository.update(save.id,save)
        if save.id is None:
                raise RuntimeError(f"The id of the save {save.name} is None")

        return SaveDTOOut(
            id=save.id,
            name=save.name,
            player1=save.player1,
            player2=save.player2,
            data=None
        )
        



    
    async def update(self, id: int, data: SaveDTOIn) -> SaveDTOOut:
        """Updates the existing file and corresponding metadata.

        Args:
            id (int): Identifier of the save to update.
            data (SaveDTOIn): New metadata and content.

        Returns:
            SaveDTOOut: Updated metadata, with ``data=None``.

        Raises:
            ValueError: If no metadata matches the identifier.
            RuntimeError: If the path or identifier is absent.
        """
        save = await self._saveRepository.get(id)
        if save is None:
            raise ValueError(f"Save {id} doesn't existe")
        if save.path is None:
            raise RuntimeError(f"Save {id} have no path")
        
        await self._fileRepositry.update(save.path,FileEntity(
             path=save.path,
             data=data.data
        ))

        save.name = data.name
        save.player1 = data.player1
        save.player2 = data.player2
        save = await self._saveRepository.update(id,save)

        if save.id is None:
                raise RuntimeError(f"The id of the save {save.name} is None")

        return SaveDTOOut(
            id=save.id,
            name=save.name,
            player1=save.player1,
            player2=save.player2,
            data=None
        )
        
    
    async def delete(self, id: int) -> bool:
        """Deletes the S3 file before the associated SQL metadata.

        Args:
            id (int): Identifier of the save to delete.

        Returns:
            bool: ``True`` if the file and SQL row were deleted.

        Raises:
            ValueError: If no metadata matches the identifier.
            RuntimeError: If the path is absent or the S3 file cannot be found.
        """
        save = await self._saveRepository.get(id)
        if save is None:
            raise ValueError(f"Save {id} doesn't existe")
        if save.path is None:
            raise RuntimeError(f"Save {id} have no path")
        
        file = await self._fileRepositry.get(save.path)
        if file is None:
            raise RuntimeError(f"Save {id} with path {save.path} doesn't exist in the file server")

        idDeleted = await self._fileRepositry.delete(save.path)
        if not idDeleted:
            return False
        
        return await self._saveRepository.delete(id)
