from abc import ABC
from pydantic import BaseModel, PrivateAttr, computed_field

class Entity(ABC,BaseModel):

    _pv: int = PrivateAttr()
    _move: int = PrivateAttr()
    _attack: int = PrivateAttr()
    _defense: int = PrivateAttr()
    _range: int = PrivateAttr()
    _posx: int = PrivateAttr()
    _posy: int = PrivateAttr()

    def __init__(self, pv: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int):
        super().__init__()

        self.pv = pv
        self.move = move
        self.attack = attack
        self.defense = defense
        self.range = range
        self.posx = posx
        self.posy = posy

    @computed_field
    @property
    def pv(self) -> int:
        return self._pv
    
    @pv.setter
    def pv(self, valeur: int):
        self._pv = valeur
    
    @computed_field
    @property
    def move(self) -> int:
        return self._move
    
    @move.setter
    def move(self, valeur : int):
        self._move = valeur

    @computed_field
    @property
    def attack(self) -> int:
        return self._attack
    
    @attack.setter
    def attack(self, valeur : int):
        self._attack = valeur

    @computed_field
    @property
    def defense(self) -> int:
        return self._defense
    
    @defense.setter
    def defense(self, valeur: int):
        self._defense = valeur

    @computed_field
    @property
    def range(self) -> int:
        return self._range
    
    @range.setter
    def range(self, valeur: int):
        self._range = valeur
    
    @computed_field
    @property
    def posx(self) -> int:
        return self._posx
    
    @posx.setter
    def posx(self, valeur: int):
        self._posx = valeur
    
    @computed_field
    @property
    def posy(self) -> int:
        return self._posy
    
    @posy.setter
    def posy(self, valeur: int):
        self._posy = valeur
    


# --- TEST JSON ---
hero = Entity(pv=100, move=3, attack=3, defense=3, range=3, posx=3, posy=3)

# Génère un JSON parfait SANS tiret bas !
print(hero.model_dump_json(indent=2))
