from typing import List
from pydantic import BaseModel, PrivateAttr, computed_field
from models.entities.AbcPlayer import AbcPlayer
from models.board.Grid import Grid
from models.board.Map import Map

class Board(BaseModel):
    _grids: List[Grid] = PrivateAttr()
    _currentMap: Map | None = PrivateAttr(None)
    _players: List[AbcPlayer] = PrivateAttr()

    def __init__(self, grids: List[Grid], players: List[AbcPlayer]):
        super().__init__()

        self._grids = grids
        self._players = players

    
    @computed_field
    @property
    def grids(self) -> List[Grid]:
        return self._grids
    
    @computed_field
    @property
    def currentMap(self) -> Map | None:
        return self._currentMap
    
    @computed_field
    @property
    def players(self) -> List[AbcPlayer]:
        return self._players
    

    def createMap(self, level: int):
        self._currentMap = Map(self.grids[level],self._players)
    

