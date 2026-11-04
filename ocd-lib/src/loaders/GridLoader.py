from interfaces.ILoader import ILoader


class GridLoader(ILoader):
    """
    A loader that creates the grids of the game.

    Attributes:
        None

    Methods:
        load(self, partie: str) -> bool:
            Load the grids of the given game.
    """

    def load(self, partie: str) -> bool:
        """
        Load the grids of the given game.

        Args:
            partie (str): The name of the game to load.

        Returns:
            bool: True if the grids have been loaded, False otherwise.
        """
        raise NotImplementedError
