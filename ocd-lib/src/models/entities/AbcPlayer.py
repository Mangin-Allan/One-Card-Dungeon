from abc import abstractmethod

from models.entities.AbcEntity import AbcEntity
from pydantic import PrivateAttr, computed_field


class AbcPlayer(AbcEntity):
    
    _move_total: int = PrivateAttr()
    _attack_total: int = PrivateAttr()
    _defense_total: int = PrivateAttr()
    _max_pv: int = PrivateAttr()

    def __init__(self, pv: int, max_pv: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, move_total: int, attack_total: int, defense_total: int):
        
        super().__init__(pv=pv, move=move, attack=attack, defense=defense, range=range, posx=posx, posy=posy)
        
        self.move_total = move_total
        self.attack_total = attack_total
        self.defense_total = defense_total
        self.max_pv = max_pv

    @abstractmethod
    def skill(self) -> None:
        pass


    @computed_field
    @property
    def move_total(self) -> int:
        return self._move_total
    
    @move_total.setter
    def move_total(self, valeur: int):
        self._move_total = valeur

    @computed_field
    @property
    def attack_total(self) -> int:
        return self._attack_total
    
    @attack_total.setter
    def attack_total(self, valeur: int):
        self._attack_total = valeur

    @computed_field
    @property
    def defense_total(self) -> int:
        return self._defense_total
    
    @defense_total.setter
    def defense_total(self, valeur: int):
        self._defense_total = valeur
    
    @computed_field
    @property
    def max_pv(self) -> int:
        return self._max_pv
    
    @max_pv.setter
    def max_pv(self, valeur: int):
        self._max_pv = valeur
