from abc import ABC, abstractmethod
from typing import Generic, TypeVar

T = TypeVar("T")

class ISaver(ABC, Generic[T]):
    """
    A saver that stores the current game.

    Attributes:
        None

    Methods:
        save(self, file_path: str, data: T) -> None:
            Save the current game.
    """

    @abstractmethod
    def save(self, file_path: str, data: T) -> None:
        """
        Save the current game.

        Args:
            file_path (str): The path to the file into save the data.
            data (T): The data to save.
        """
    
    @abstractmethod
    def serialise(self, data: T) -> str:
        """
        Convert the data to a savable json string.

        Args:
            data (T): The data to save.

        Returns:
            str: The savable string.
        """
