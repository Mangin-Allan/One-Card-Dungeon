"""Shared contract for controllers exposed by FastAPI."""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from ocd_api_rest.shared.FilterOption import FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage

TIn = TypeVar("TIn")
TOut = TypeVar("TOut")

class AbcController(ABC, Generic[TIn,TOut]):
    """Declares the five REST operations implemented by resources.

    Type parameters:
        TIn: DTO accepted by create and update operations.
        TOut: DTO returned by HTTP operations.
    """

    @staticmethod
    @abstractmethod
    async def get(id: int) -> TOut:
        """Retrieves one resource.

        Args:
            id (int): Resource identifier.

        Returns:
            TOut: Public representation of the resource.
        """
    
    @staticmethod
    @abstractmethod
    async def getAll(
        filters: FilterOption | None = None,
    ) -> ResponcePage[TOut]:
        """Returns a filtered and paginated collection.

        Args:
            filters (FilterOption | None): Optional filters, ordering, and pagination.

        Returns:
            ResponcePage[TOut]: Page of matching resources.
        """
    
    @staticmethod
    @abstractmethod
    async def create(data: TIn) -> TOut:
        """Creates a new resource.

        Args:
            data (TIn): Input data for the resource.

        Returns:
            TOut: Created public representation.
        """
    
    @staticmethod
    @abstractmethod
    async def update(id: int, data: TIn) -> TOut:
        """Updates an existing resource.

        Args:
            id (int): Identifier of the resource to update.
            data (TIn): New resource data.

        Returns:
            TOut: Updated public representation.
        """
    
    @staticmethod
    @abstractmethod
    async def delete(id: int) -> bool:
        """Deletes an existing resource.

        Args:
            id (int): Identifier of the resource to delete.

        Returns:
            bool: ``True`` if the resource was deleted.
        """
        
    