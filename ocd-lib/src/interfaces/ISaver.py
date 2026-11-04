from abc import ABC, abstractmethod


class ISaver(ABC):
    """
    A saver that stores the current game.

    Attributes:
        None

    Methods:
        save(self) -> bool:
            Save the current game.
    """

    @abstractmethod
    def save(self) -> bool:
        """
        Save the current game.

        Returns:
            bool: True if the game has been saved, False otherwise.
        """
