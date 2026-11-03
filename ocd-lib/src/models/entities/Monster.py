from models.entities.AbcEntity import AbcEntity
from pydantic import PrivateAttr, computed_field


class Monster(AbcEntity):

    _name: str = PrivateAttr()

    def __init__(self, pv: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, name: str):

        super().__init__(pv=pv, move=move, attack=attack, defense=defense, range=range, posx=posx, posy=posy)

        self.name = name
    
    @computed_field
    @property
    def name(self) -> str:
        return self._name
    
    @name.setter
    def name(self, valeur: str):
        self._name = valeur