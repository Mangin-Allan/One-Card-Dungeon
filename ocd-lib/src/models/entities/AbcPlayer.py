from abc import abstractmethod
from pydantic import PrivateAttr, computed_field

from models.entities.AbcEntity import AbcEntity 

class AbcPlayer(AbcEntity):
    
    _moveTotal: int = PrivateAttr()
    _attackTotal: int = PrivateAttr()
    _defenseTotal: int = PrivateAttr()

    def __init__(self, pv: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, moveTotal: int, attackTotal: int, defenseTotal: int):
        
        super().__init__(pv=pv, move=move, attack=attack, defense=defense, range=range, posx=posx, posy=posy)
        
        self.moveTotal = moveTotal
        self.attackTotal = attackTotal
        self.defenseTotal = defenseTotal

    @abstractmethod
    def skill(self) -> None:
        pass


    @computed_field
    @property
    def moveTotal(self) -> int:
        return self._moveTotal
    
    @moveTotal.setter
    def moveTotal(self, valeur: int):
        self._moveTotal = valeur

    @computed_field
    @property
    def attackTotal(self) -> int:
        return self._attackTotal
    
    @attackTotal.setter
    def attackTotal(self, valeur: int):
        self._attackTotal = valeur

    @computed_field
    @property
    def defenseTotal(self) -> int:
        return self._defenseTotal
    
    @defenseTotal.setter
    def defenseTotal(self, valeur: int):
        self._defenseTotal = valeur
