from pydantic import BaseModel, PrivateAttr, computed_field


class Tile(BaseModel):
    _walkable : bool = PrivateAttr()
    _spawnMonster : bool = PrivateAttr()
    _spawnPlayer : bool = PrivateAttr()



    def __init__(self, walkable: bool, spawnMonster: bool, spawnPlayer: bool):
        super().__init__()
        
        self._walkable = walkable
        self._spawnMonster = spawnMonster
        self._spawnPlayer = spawnPlayer

    
    @computed_field
    @property
    def walkable(self) -> bool:
        return self._walkable
    

    @computed_field
    @property
    def spawnMonster(self) -> bool:
        return self._spawnMonster
    
    
    @computed_field
    @property
    def spawnPlayer(self) -> bool:
        return self._spawnPlayer
    
    # @spawnPlayer.setter
    # def spawnPlayer(self, value: bool):
    #     self._spawnPlayer = value
    




    


