from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")

class ILoader(BaseModel, ABC, Generic[T]):
    """
    An interface for loading data from files.
    """

    @abstractmethod
    def load(self, file_path: str) -> T:
        """
        Load data from a file.

        Args:
            file_path (str): The path to the file to load.
        """