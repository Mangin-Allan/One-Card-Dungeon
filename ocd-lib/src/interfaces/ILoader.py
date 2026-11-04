from abc import ABC, abstractmethod


class ILoader(ABC):
    """
    A loader that restores a game.

    Attributes:
        None

    Methods:
        load(self, partie: str) -> bool:
            Load the given game.
    """

    @abstractmethod
    def load(self, partie: str) -> bool:
        """
        Load the given game.

        Args:
            partie (str): The name of the game to load.

        Returns:
            bool: True if the game has been loaded, False otherwise.
        """
