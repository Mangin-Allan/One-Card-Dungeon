"""Base contract for application services."""

from typing import Generic, TypeVar

from ocd_api_rest.interfaces.IRepo import IRepo

TIn = TypeVar("TIn")
TOut = TypeVar("TOut")
TEntity = TypeVar("TEntity")

class AbcService(IRepo[TIn,TOut], Generic[TIn,TOut,TEntity]):
    """Coordinates repositories in order to apply actions.

    Type parameters:
        TIn: DTO or object accepted as input.
        TOut: DTO or object returned to the controller.
        TEntity: Entity manipulated by repositories.
    """