"""FastAPI routes for managing saves."""

from typing import ClassVar, TypeVar

from fastapi import APIRouter, HTTPException
from ocd_api_rest.dtos.SaveDTOIn import SaveDTOIn
from ocd_api_rest.dtos.SaveDTOOut import SaveDTOOut
from ocd_api_rest.interfaces.AbcController import AbcController
from ocd_api_rest.services.SaveService import SaveService
from ocd_api_rest.shared.FilterOption import FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage

T = TypeVar("T")


class SaveController(AbcController[SaveDTOIn,SaveDTOOut]):
    """Exposes CRUD operations for ``/saves`` resources.

    Attributes:
        router (ClassVar[APIRouter]): FastAPI router containing all save routes.
        _service (ClassVar[SaveService | None]): Shared service instance; created
            on first use.
    """

    router: ClassVar[APIRouter] = APIRouter()
    _service: ClassVar[SaveService | None] = None

    @classmethod
    def _get_service(cls) -> SaveService:
        """Builds once the shared service used by the routes.

        Returns:
            SaveService: Shared save service.
        """
        if cls._service is None:
            cls._service = SaveService()
        return cls._service

    @staticmethod
    def _require_result(result: T | None) -> T:
        """Converts an absent result into an HTTP 404 response.

        Args:
            result (T | None): Result that may be absent from the service.

        Returns:
            T: Verified non-null result.

        Raises:
            HTTPException: With status 404 if the result is ``None``.
        """
        if result is None:
            raise HTTPException(status_code=404, detail="Save not found")
        return result

    @router.get("/{id}")
    @staticmethod
    async def get(id: int) -> SaveDTOOut:
        """GET ``/saves/{id}`` returns a complete save.

        Args:
            id (int): Numeric save identifier.

        Returns:
            SaveDTOOut: Save metadata and content.

        Raises:
            HTTPException: 404 if absent, 400 for an invalid value,
                or 500 for another internal error.
        """
        try:
            return SaveController._require_result(
                await SaveController._get_service().get(id)
            )
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        # note : on fait passer dirrectement les erreur à fastapi ? il les affiche dans les logs et donne une 500 dans tout les cas
        # except Exception as error:
        #     raise HTTPException(
        #         status_code=500, detail="Internal server error"
        #     ) from error

    @router.get("/")
    @staticmethod
    async def getAll(
        filters: FilterOption | None = None,
    ) -> ResponcePage[SaveDTOOut]:
        """GET ``/saves/`` returns a filtered and ordered page.

        Args:
            filters (FilterOption | None): Filter, ordering, and pagination options; uses defaults
                when absent.

        Returns:
            ResponcePage[SaveDTOOut]: Save page without content.
        
        Raises:
            HTTPException: 400 for an invalid value,
                or 500 for another internal error.
        """
        try:
            filter_option = filters if filters is not None else FilterOption()
            return SaveController._require_result(
                await SaveController._get_service().getAll(filter_option)
            )
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        # except Exception as error:
        #     raise HTTPException(
        #         status_code=500, detail="Internal server error"
        #     ) from error

    @router.post("/")
    @staticmethod
    async def create(data: SaveDTOIn) -> SaveDTOOut:
        """POST ``/saves/`` creates metadata and the file.

        Args:
            data (SaveDTOIn): Name, associated players, and content of the new save.

        Returns:
            SaveDTOOut: Metadata of the created save.
        
        Raises:
            HTTPException: 400 for an invalid value,
                or 500 for another internal error.
        """
        try:
            return SaveController._require_result(
                await SaveController._get_service().create(data)
            )
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        # except Exception as error:
        #     raise HTTPException(
        #         status_code=500, detail="Internal server error"
        #     ) from error

    @router.put("/{id}")
    @staticmethod
    async def update(id: int, data: SaveDTOIn) -> SaveDTOOut:
        """PUT ``/saves/{id}`` updates the SQL row and S3 file.

        Args:
            id (int): Identifier of the save to update.
            data (SaveDTOIn): New metadata and content.

        Returns:
            SaveDTOOut: Metadata of the updated save.
        
        Raises:
            HTTPException: 400 for an invalid value,
                or 500 for another internal error.
        """
        try:
            return SaveController._require_result(
                await SaveController._get_service().update(id, data)
            )
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        # except Exception as error:
        #     raise HTTPException(
        #         status_code=500, detail="Internal server error"
        #     ) from error

    @router.delete("/{id}")
    @staticmethod
    async def delete(id: int) -> bool:
        """DELETE ``/saves/{id}`` deletes the file and then the SQL row.

        Args:
            id (int): Identifier of the save to delete.

        Returns:
            bool: ``True`` if the file and SQL row were deleted.
        
        Raises:
            HTTPException: 400 for an invalid value,
                or 500 for another internal error.
        """
        try:
            return SaveController._require_result(
                await SaveController._get_service().delete(id)
            )
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        # except Exception as error:
        #     raise HTTPException(
        #         status_code=500, detail="Internal server error"
        #     ) from error