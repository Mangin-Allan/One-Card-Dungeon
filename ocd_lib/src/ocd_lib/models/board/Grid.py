
from pydantic import BaseModel, PrivateAttr, computed_field

from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.AbcEntity import AbcEntity


class Grid(BaseModel):
    """
    A class that store data about a grid.

    Attributes:
        tiles (list[list[Tile]]): The 2D list that represents the grid.
        monster (AbcEntity): The monster assigned to this grid.

    Methods:
        None      
    """

    _tiles: list[list[Tile]] = PrivateAttr([])
    _monster: AbcEntity = PrivateAttr()

    def __init__(self, tiles: list[list[Tile]], monster: AbcEntity):
        """
        Create a grid.

        Args:
            tiles (list[list[Tile]]): The 2D list that represents the grid.
            monster (AbcEntity): The monster assigned to this grid.
        """

        super().__init__()

        self._tiles = tiles
        self._monster = monster
        


    @computed_field
    @property
    def tiles(self) -> list[list[Tile]]:
        """
        The current grid.

        Returns:
            list[list[Tile]]: The 2D list that represents the grid.
        """
        return self._tiles
    


    @computed_field
    @property
    def monster(self) -> AbcEntity:
        """
        The monster assigned to this grid.

        Returns:
            AbcEntity: The monster assigned to this grid.
        """
        return self._monster
    
