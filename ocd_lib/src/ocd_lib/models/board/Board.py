
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from pydantic import BaseModel, PrivateAttr, computed_field


class Board(BaseModel):
    """
    A class that store the whole game.

    Attributes:
        grids (list[Grid]): The list of grid to play.
        current_map (Map | None): The map currently played. None when not selected.
        players (list[AbcPlayer]): The list of player in the game.
        turn_number (int): The current turn number, shared across levels.
    
    Methods:
        createMap(level: int) -> None:
            Wipe the current map and replace it with the one of the level. 
    """
    _grids: list[Grid] = PrivateAttr()
    _current_map: Map | None = PrivateAttr(None)
    _current_map_index: int | None = PrivateAttr(None)
    _turn_number: int = PrivateAttr(1)
    _players: list[AbcPlayer] = PrivateAttr()

    def __init__(
        self,
        grids: list[Grid],
        players: list[AbcPlayer],
        current_map_index: int | None = None,
        turn_number: int = 1,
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
        self.set_turn_number(turn_number)

    
    @computed_field
    @property
    def grids(self) -> list[Grid]:
        """
        The list of grid to play.

        Returns:
            list[Grid]: The list of grid to play.
        """
        return self._grids
    
    def copy_for_simulation(self) -> "Board":
        """
        Copy the board to play a move in advance (the bot): copied players and current map,
        same grids. Nothing done on the copy changes this board.

        Returns:
            Board: The copy of the board.
        """
        players = [player.copy_for_simulation() for player in self._players]
        clone = Board.model_construct()
        clone._grids = self._grids
        clone._players = players
        clone._current_map_index = self._current_map_index
        clone._turn_number = self._turn_number
        clone._current_map = None if self._current_map is None else self._current_map.copy_for_simulation(players)
        return clone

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
    def turn_number(self) -> int:
        """The current turn number, starting at 1 and shared across levels."""
        return self._turn_number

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
        self._build_map(level)

    def advance_turn(self) -> None:
        """Record the start of the next turn."""
        self._turn_number += 1

    def reset_turn_number(self) -> None:
        """Reset the turn counter when a new game starts."""
        self._turn_number = 1

    def set_turn_number(self, turn_number: int) -> None:
        """Set a restored or synchronized turn number."""
        if not isinstance(turn_number, int) or isinstance(turn_number, bool) or turn_number < 1:
            raise ValueError("The turn number must be a positive integer.")
        self._turn_number = turn_number

    def _build_map(self, level: int) -> Map:
        """
        Replace the current map with a new one of the level, and return it.

        Raises:
            ValueError: If the grid index is unknown
        """
        if not 0 <= level < len(self._grids):
            raise ValueError(f"Unknown grid index: {level}.")

        self._set_current_map_index(level)
        current_map = Map(self.grids[level], self._players) # type: ignore -> AbcPlayer est bien fille de AbcEntity
        self._current_map = current_map
        return current_map

    def resumeMap(self, level: int, monsters: list[tuple[int, int, int]]) -> None:
        """
        Create the map of a level as it was saved: each player keeps its position,
        and only the saved monsters (the ones still alive) are brought back,
        with their position and health points.

        Args:
            level (int): The index/level of the map to resume. It start at 0.
            monsters (list[tuple[int, int, int]]): The (posx, posy, hp) of each monster still alive.

        Raises:
            ValueError: If the grid index is unknown.
        """
        positions = [(player.posx, player.posy) for player in self._players]
        current_map = self._build_map(level)

        for player, (posx, posy) in zip(self._players, positions):
            player.posx, player.posy = posx, posy

        resumed: list[AbcEntity] = []
        for posx, posy, hp in monsters:
            monster = self._grids[level].monster.model_copy()
            monster.posx, monster.posy, monster.hp = posx, posy, hp
            resumed.append(monster)
        current_map.monsters[:] = resumed

    def _set_current_map_index(self, level: int | None):
        # ne charge pas la grile si pas none ?
        if level is not None and not 0 <= level < len(self._grids):
            raise ValueError(f"Unknown grid index: {level}.")
        self._current_map_index = level
