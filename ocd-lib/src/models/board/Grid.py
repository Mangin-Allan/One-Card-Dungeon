
from models.board.Tile import Tile
from models.entities.AbcEntity import AbcEntity
from pydantic import BaseModel, PrivateAttr, computed_field


class Grid(BaseModel):
    _tiles: list[list[Tile]] = PrivateAttr([])
    _monster: AbcEntity = PrivateAttr()

    def __init__(self, tiles: list[list[Tile]], monster: AbcEntity):
        super().__init__()

        self._tiles = tiles
        self._monster = monster
        


    @computed_field
    @property
    def tiles(self) -> list[list[Tile]]:
        return self._tiles
    


    @computed_field
    @property
    def monster(self) -> AbcEntity:
        return self._monster
    
