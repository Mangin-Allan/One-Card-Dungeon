
from models.board.Grid import Grid
from models.board.Map import Map
from models.entities.AbcPlayer import AbcPlayer
from pydantic import BaseModel, PrivateAttr, computed_field


class Board(BaseModel):
    _grids: list[Grid] = PrivateAttr()
    _currentMap: Map | None = PrivateAttr(None)
    _players: list[AbcPlayer] = PrivateAttr()

    def __init__(self, grids: list[Grid], players: list[AbcPlayer]):
        super().__init__()

        self._grids = grids
        self._players = players

    
    @computed_field
    @property
    def grids(self) -> list[Grid]:
        return self._grids
    
    @computed_field
    @property
    def currentMap(self) -> Map | None:
        return self._currentMap
    
    @computed_field
    @property
    def players(self) -> list[AbcPlayer]:
        return self._players
    

    def createMap(self, level: int):
        self._currentMap = Map(self.grids[level],self._players)
    

