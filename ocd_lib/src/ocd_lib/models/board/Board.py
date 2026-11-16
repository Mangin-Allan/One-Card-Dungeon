
from pydantic import BaseModel, PrivateAttr, computed_field

from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


class Board(BaseModel):
    """
    A class that store the whole game.

    Attributes:
        grids (list[Grid]): The list of grid to play.
        current_map (Map | None): The map currently played. None when not selected.
        players (list[AbcPlayer]): The list of player in the game.
    
    Methods:
        createMap(level: int) -> None:
            Wipe the current map and replace it with the one of the level. 
    """
    _grids: list[Grid] = PrivateAttr()
    _current_map: Map | None = PrivateAttr(None)
    _current_map_index: int | None = PrivateAttr(None)
    _players: list[AbcPlayer] = PrivateAttr()

    def __init__(
        self,
        grids: list[Grid],
        players: list[AbcPlayer],
        current_map_index: int | None = None,
    ):
        """
        Create a board.

        Args:
            grids (list[Grid]): The list of grid to play.
            players (list[AbcPlayer]): The list of player for this game.
        """
        super().__init__()

        self._grids = grids
        self._players = players
        self._set_current_map_index(current_map_index)

    
    @computed_field
    @property
    def grids(self) -> list[Grid]:
        """
        The list of grid to play.

        Returns:
            list[Grid]: The list of grid to play.
        """
        return self._grids
    
    @computed_field
    @property
    def current_map(self) -> Map | None:
        """
        The map currently played. 
        None when not selected.

        Returns:
            Map | None: The map currently played.
        """
        return self._current_map

    @computed_field
    @property
    def current_map_index(self) -> int | None:
        return self._current_map_index

    @computed_field
    @property
    def players(self) -> list[AbcPlayer]:
        """
        The list of player in the game.

        Returns:
            list[AbcPlayer]: The list of player in the game.
        """
        return self._players
    

    def createMap(self, level: int) -> None:
        """
        Wipe the current map and replace it with the one of the level.

        Args:
            level (int): The index/level of the map to create. It start at 0.
        
        Raises:
            ValueError: If the grid index is unknown
        """
        if not 0 <= level < len(self._grids):
            raise ValueError(f"Unknown grid index: {level}.")
        
        self._set_current_map_index(level)
        self._current_map = Map(self.grids[level], self._players) # type: ignore -> AbcPlayer est bien fille de AbcEntity

    def _set_current_map_index(self, level: int | None):
        # ne charge pas la grile si pas none ?
        if level is not None and not 0 <= level < len(self._grids):
            raise ValueError(f"Unknown grid index: {level}.")
        self._current_map_index = level
