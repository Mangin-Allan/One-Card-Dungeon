"""Shared contract for controllers exposed by FastAPI."""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from ocd_api_rest.shared.FilterOption import FilterOption
from ocd_api_rest.shared.ResponcePage import ResponcePage

TIn = TypeVar("TIn")
TOut = TypeVar("TOut")

class AbcController(ABC, Generic[TIn,TOut]):
    """Declares the five REST operations implemented by resources.

    Every operation receives ``player_id``, the player authenticated by the
    token of the request.

    Type parameters:
        TIn: DTO accepted by create and update operations.
        TOut: DTO returned by HTTP operations.
    """

    @staticmethod
    @abstractmethod
    async def get(id: int, player_id: int) -> TOut:
        """Retrieves one resource.

        Args:
            id (int): Resource identifier.
            player_id (int): Identifier of the authenticated player.

        Returns:
            TOut: Public representation of the resource.
        """
    
    @staticmethod
    @abstractmethod
    async def getAll(
        player_id: int,
        filters: FilterOption | None = None,
    ) -> ResponcePage[TOut]:
        """Returns a filtered and paginated collection.

        Args:
            player_id (int): Identifier of the authenticated player.
            filters (FilterOption | None): Optional filters, ordering, and pagination.

        Returns:
            ResponcePage[TOut]: Page of matching resources.
        """
    
    @staticmethod
    @abstractmethod
    async def create(data: TIn, player_id: int) -> TOut:
        """Creates a new resource.

        Args:
            data (TIn): Input data for the resource.
            player_id (int): Identifier of the authenticated player.

        Returns:
            TOut: Created public representation.
        """
    
    @staticmethod
    @abstractmethod
    async def update(id: int, data: TIn, player_id: int) -> TOut:
        """Updates an existing resource.

        Args:
            id (int): Identifier of the resource to update.
            data (TIn): New resource data.
            player_id (int): Identifier of the authenticated player.

        Returns:
            TOut: Updated public representation.
        """
    
    @staticmethod
    @abstractmethod
    async def delete(id: int, player_id: int) -> bool:
        """Deletes an existing resource.

        Args:
            id (int): Identifier of the resource to delete.
            player_id (int): Identifier of the authenticated player.

        Returns:
            bool: ``True`` if the resource was deleted.
        """
        
    