from typing import Generic, TypeVar
from ocd_api_rest.interfaces.IRepo import IRepo

TIn = TypeVar("TIn")
TOut = TypeVar("TOut")
TEntity = TypeVar("TEntity")

class AbcService(IRepo[TIn,TOut], Generic[TIn,TOut,TEntity]):
    """
    """