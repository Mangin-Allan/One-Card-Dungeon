"""Generic model for paginated repository results."""

from typing import Generic, TypeVar

from pydantic import BaseModel


T = TypeVar("T")

class ResponcePage(BaseModel, Generic[T]):
    """Generic result returned by a paginated ``getAll`` call.

    Attributes:
        data (list[T]): Items present on the requested page.
        page (int): Requested one-based page number.
        total_page (int): Number of pages for the current filter expression.
    """

    data: list[T]
    page: int
    total_page: int