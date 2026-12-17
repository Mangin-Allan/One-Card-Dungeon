
from ctypes import ArgumentError

from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from pydantic import BaseModel, PrivateAttr, computed_field


class Map(BaseModel):
    """
    A class that store the current state of the game.

    Attributes:
        grid (Grid): The current grid.
        monsters (list[AbcEntity]): The list of monster for this map.
        players (list[AbcPlayer]): The list of player for this map.
    
    Methods:
        None  
    """

    _grid: Grid = PrivateAttr()
    _monsters: list[AbcEntity] = PrivateAttr([])
    _players: list[AbcPlayer] = PrivateAttr([])

    def __init__(self, grid: Grid, players: list[AbcPlayer]):
        """
        Create a Map.
        It will automaticaly instantiate the monsters with the right position.

        Args:
            grid (Grid): The grid to play on this map.
            players (list[AbcPlayer]): The list of player for this map.
        """
        super().__init__()

        self._grid = grid

        player_number = 0
        for row in range(len(grid.tiles)):
            for col in range(len(grid.tiles[row])):
                if(grid.tiles[row][col].spawn_monster):
                    monster: AbcEntity = grid.monster.model_copy()
                    monster.posx = col
                    monster.posy = row
                    self._monsters.append(monster)
                elif(grid.tiles[row][col].spawn_player and len(players) != player_number):
                    player: AbcPlayer = players[player_number]
                    player_number += 1
                    player.posx = col
                    player.posy = row
                    self._players.append(player)
        
        if len(self.players) != len(players):
            raise ArgumentError("not enough player spawn tile")


    def copy_for_simulation(self, players: list[AbcPlayer]) -> "Map":
        """
        Copy the map to play a move in advance (the bot): same grid, copied monsters (the dead
        ones included, so that their indexes stay the same) and the given players.

        Args:
            players (list[AbcPlayer]): The copied players to put on the map.

        Returns:
            Map: The copy of the map.
        """
        clone = Map.model_construct()
        clone._grid = self._grid
        clone._players = list(players)
        clone._monsters = [monster.copy_for_simulation() for monster in self._monsters]
        return clone

    @computed_field
    @property
    def grid(self) -> Grid:
        """
        The grid played on this map.

        Returns:
            Grid: The grid played on this map.
        """
        return self._grid
    
    @computed_field
    @property
    def monsters(self) -> list[AbcEntity]:
        """
        The list of monster on this map.

        Returns:
            list[AbcEntity]: The list of monster on this map.
        """
        return self._monsters
    
    @computed_field
    @property
    def players(self) -> list[AbcPlayer]:
        """
        The list of player on this map.

        Returns:
            list[AbcPlayer]: The list of player on this map.
        """
        return self._players

