"""Shared contract for persistent repositories."""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from ocd_api_rest.shared.ResponcePage import ResponcePage
from ocd_api_rest.shared.FilterOption import FilterOption


TIn = TypeVar("TIn")
TOut = TypeVar("TOut")

class IRepo(Generic[TIn,TOut], ABC):
    """Minimal interface for CRUD operations and paginated collections.

    Type parameters:
        TIn: Type accepted during creation or update.
        TOut: Type returned by repository operations.
    """

    @abstractmethod
    async def get(self, id: int) -> TOut | None:
        """Retrieves a value by identifier, or returns ``None``.

        Args:
            id (int): Unique identifier of the value to retrieve.

        Returns:
            TOut | None: Found value, or ``None`` if no value matches.
        """
    
    @abstractmethod
    async def getAll(self, filters: FilterOption) -> ResponcePage[TOut]:
        """Returns a filtered and paginated collection.

        Args:
            filters (FilterOption): Conditions, ordering, and pagination to apply.

        ``FilterOption`` is storage-independent at the interface level. A
        concrete repository is responsible for applying the filter expression
        using the appropriate implementation (SQL, files, memory, etc.).

        Returns:
            ResponcePage[TOut]: Page containing the items and total page count.
        """
    @abstractmethod
    async def create(self, data: TIn) -> TOut:
        """Creates a new value from the supplied object.

        Args:
            data (TIn): Data required for creation.

        Returns:
            TOut: Value created after persistence.
        """
    
    @abstractmethod
    async def update(self, id: int, data: TIn) -> TOut:
        """Replaces or updates an existing value by identifier.

        Args:
            id (int): Identifier of the value to update.
            data (TIn): New value data.

        Returns:
            TOut: Updated value after persistence.
        """
    
    @abstractmethod
    async def delete(self, id: int) -> bool:
        """Deletes a value and indicates whether deletion occurred.

        Args:
            id (int): Identifier of the value to delete.

        Returns:
            bool: ``True`` if deletion occurred, otherwise ``False``.
        """