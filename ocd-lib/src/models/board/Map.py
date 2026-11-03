from typing import List
from pydantic import BaseModel, PrivateAttr, computed_field
from models.entities.AbcEntity import AbcEntity
from models.entities.Abc_player import PlayerAbs
from models.board.Grid import Grid



class Map(BaseModel):
    _grid: Grid = PrivateAttr()
    _monsters: List[AbcEntity] = PrivateAttr([])
    _players: List[PlayerAbs] = PrivateAttr([])

    def __init__(self, grid: Grid, players: List[PlayerAbs]):
        super().__init__()

        self._grid = grid

        for row in range(len(grid.tiles)):
            for col in range(len(grid.tiles[row])):
                if(grid.tiles[row][col].spawnMonster):
                    monster: AbcEntity = grid.monster.model_copy()
                    monster.posx = row
                    monster.posy = col
                    self._monsters.append(monster)
                elif(grid.tiles[row][col].spawnPlayer and len(players) != 0):
                    player: PlayerAbs = players.pop(0)
                    player.posx = row
                    player.posy = col
                    self._players.append(player)
                    


    @computed_field
    @property
    def grid(self) -> Grid:
        return self._grid
    
    @computed_field
    @property
    def monsters(self) -> List[AbcEntity]:
        return self._monsters
    
    @computed_field
    @property
    def player(self) -> List[PlayerAbs]:
        return self._players

