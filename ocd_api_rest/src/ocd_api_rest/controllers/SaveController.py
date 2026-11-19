from typing import ClassVar, TypeVar

from fastapi import HTTPException

from ocd_api_rest.dtos.SaveDTOIn import SaveDTOIn
from ocd_api_rest.dtos.SaveDTOOut import SaveDTOOut
from ocd_api_rest.interfaces.AbcController import AbcController
from ocd_api_rest.services.SaveService import SaveService
from ocd_api_rest.shared.FilterOption import FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage

T = TypeVar("T")


class SaveController(AbcController[SaveDTOIn,SaveDTOOut]):
    _service: ClassVar[SaveService | None] = None

    @classmethod
    def _get_service(cls) -> SaveService:
        if cls._service is None:
            cls._service = SaveService()
        return cls._service

    @staticmethod
    def _require_result(result: T | None) -> T:
        if result is None:
            raise HTTPException(status_code=404, detail="Save not found")
        return result

    @classmethod
    async def get(cls, id: int) -> SaveDTOOut:
        try:
            return cls._require_result(await cls._get_service().get(id))
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except Exception as error:
            raise HTTPException(
                status_code=500, detail="Internal server error"
            ) from error

    @classmethod
    async def getAll(cls, filters: FilterOption) -> ResponcePage[SaveDTOOut]:
        try:
            return cls._require_result(
                await cls._get_service().getAll(filters)
            )
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except Exception as error:
            raise HTTPException(
                status_code=500, detail="Internal server error"
            ) from error

    @classmethod
    async def create(cls, data: SaveDTOIn) -> SaveDTOOut:
        try:
            return cls._require_result(await cls._get_service().create(data))
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except Exception as error:
            raise HTTPException(
                status_code=500, detail="Internal server error"
            ) from error

    @classmethod
    async def update(cls, id: int, data: SaveDTOIn) -> SaveDTOOut:
        try:
            return cls._require_result(await cls._get_service().update(id, data))
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except Exception as error:
            raise HTTPException(
                status_code=500, detail="Internal server error"
            ) from error

    @classmethod
    async def delete(cls, id: int) -> bool:
        try:
            return cls._require_result(await cls._get_service().delete(id))
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except Exception as error:
            raise HTTPException(
                status_code=500, detail="Internal server error"
            ) from error