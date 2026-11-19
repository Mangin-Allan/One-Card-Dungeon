from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from ocd_api_rest.shared.ResponcePage import ResponcePage
from ocd_api_rest.shared.FilterOption import FilterOption


TIn = TypeVar("TIn")
TOut = TypeVar("TOut")

class IRepo(Generic[TIn,TOut], ABC):

    @abstractmethod
    async def get(self, id: int) -> TOut | None:
        """
        """
    
    @abstractmethod
    async def getAll(self, filters: FilterOption) -> ResponcePage[TOut]:
        """Return a filtered and paginated collection.

        ``FilterOption`` is storage-independent at the interface level. A
        concrete repository is responsible for applying the filter expression
        using the appropriate implementation (SQL, files, memory, etc.).
        """
    @abstractmethod
    async def create(self, data: TIn) -> TOut:
        """
        """
    
    @abstractmethod
    async def update(self, id: int, data: TIn) -> TOut:
        """
        """
    
    @abstractmethod
    async def delete(self, id: int) -> bool:
        """
        """