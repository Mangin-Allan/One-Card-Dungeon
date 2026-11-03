from typing import List
from pydantic import BaseModel, PrivateAttr, computed_field
from models.entities.AbcEntity import AbcEntity
from models.board.Tile import Tile


class Grid(BaseModel):
    _tiles: List[List[Tile]] = PrivateAttr([])
    _monster: AbcEntity = PrivateAttr()

    def __init__(self, tiles: List[List[Tile]], monster: AbcEntity):
        super().__init__()

        self._tiles = tiles
        self._monster = monster
        


    @computed_field
    @property
    def tiles(self) -> List[List[Tile]]:
        return self._tiles
    


    @computed_field
    @property
    def monster(self) -> AbcEntity:
        return self._monster
    
