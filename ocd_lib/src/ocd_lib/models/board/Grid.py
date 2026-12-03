
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.AbcEntity import AbcEntity
from pydantic import BaseModel, PrivateAttr, computed_field


class Grid(BaseModel):
    """
    A class that store data about a grid.

    Attributes:
        tiles (list[list[Tile]]): The 2D list that represents the grid.
        monster (AbcEntity): The monster assigned to this grid.

    Methods:
        None

    The grid never changes once created, and the copies of a game share it: it keeps what the
    paths and the sights compute on it (see VerifManager), so that the bot computes them once.
    """

    _tiles: list[list[Tile]] = PrivateAttr([])
    _monster: AbcEntity = PrivateAttr()
    _walkable_map: list[list[bool]] | None = PrivateAttr(None)
    _free_paths: dict[tuple[int, int], dict[tuple[int, int], int]] = PrivateAttr()
    _sights: dict[tuple[int, int, int, int], bool] = PrivateAttr()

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
        self._free_paths = {}
        self._sights = {}
        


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

    @property
    def walkable_map(self) -> list[list[bool]]:
        """
        Whether each tile is walkable, read once from the tiles.

        Returns:
            list[list[bool]]: The walkable flags, indexed [y][x] like the tiles.
        """
        if self._walkable_map is None:
            self._walkable_map = [[tile.walkable for tile in row] for row in self._tiles]
        return self._walkable_map

    @property
    def free_paths(self) -> dict[tuple[int, int], dict[tuple[int, int], int]]:
        """
        The paths computed without any blocked tile, by start tile (filled by VerifManager).

        Returns:
            dict[tuple[int, int], dict[tuple[int, int], int]]: The cost of each reached tile, by start tile.
        """
        return self._free_paths

    @property
    def sights(self) -> dict[tuple[int, int, int, int], bool]:
        """
        The lines of sight computed, by (x1, y1, x2, y2) (filled by VerifManager).

        Returns:
            dict[tuple[int, int, int, int], bool]: Whether the sight is clear between the two tiles.
        """
        return self._sights
