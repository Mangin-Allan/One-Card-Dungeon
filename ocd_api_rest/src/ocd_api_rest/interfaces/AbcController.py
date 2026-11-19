from abc import ABC, abstractmethod
from typing import ClassVar, Generic, TypeVar

from fastapi import APIRouter

from ocd_api_rest.shared.ResponcePage import ResponcePage
from ocd_api_rest.shared.FilterOption import FilterOption

TIn = TypeVar("TIn")
TOut = TypeVar("TOut")

class AbcController(Generic[TIn,TOut], ABC):
    router: ClassVar[APIRouter] = APIRouter()

    @classmethod
    @abstractmethod
    @router.get("/{id}")
    async def get(cls, id: int) -> TOut:
        """
        """
    
    @classmethod
    @abstractmethod
    @router.get("/")
    async def getAll(cls, filters: FilterOption) -> ResponcePage[TOut]:
        """
        """
    
    @classmethod
    @abstractmethod
    @router.post("/")
    async def create(cls, data: TIn) -> TOut:
        """
        """
    
    @classmethod
    @abstractmethod
    @router.put("/{id}")
    async def update(cls, id: int, data: TIn) -> TOut:
        """
        """
    
    @classmethod
    @abstractmethod
    @router.delete("/{id}")
    async def delete(cls, id: int) -> bool:
        """
        """
        
    