from abc import ABC, abstractmethod

from pydantic import BaseModel, PrivateAttr, computed_field


class AbcEntity(ABC,BaseModel):
    """
    A class that represents an live entity in the game.

    Attributes:
        hp (int): The health point of the entity.
        move (int): The number of move point, it represents it's move range.
        attack (int): The number of attack point.
        defense (int): The number of defense point.
        range (int): The number of range point, it represents it's attack range.
        posx (int): His x position on the map.
        posy (int): His y position on the map.

    Methods:
        None      
    """

    _hp: int = PrivateAttr()
    _move: int = PrivateAttr()
    _attack: int = PrivateAttr()
    _defense: int = PrivateAttr()
    _range: int = PrivateAttr()
    _posx: int = PrivateAttr()
    _posy: int = PrivateAttr()

    @abstractmethod
    def __init__(self, hp: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int):
        """
        Base creator of the entity.

        Args:
            hp (int): The health point of the entity.
            move (int): The number of move point, it represents it's move range.
            attack (int): The number of attack point.
            defense (int): The number of defense point.
            range (int): The number of range point, it represents it's attack range.
            posx (int): His x position on the map.
            posy (int): His y position on the map.
        
        """
        super().__init__()

        self.hp = hp
        self.move = move
        self.attack = attack
        self.defense = defense
        self.range = range
        self.posx = posx
        self.posy = posy

    @computed_field
    @property
    def hp(self) -> int:
        """
        The health point of the entity.
        """
        return self._hp
    
    @hp.setter
    def hp(self, valeur: int):
        self._hp = valeur
    
    @computed_field
    @property
    def move(self) -> int:
        """
        The number of move point, it represents it's move range.
        """
        return self._move
    
    @move.setter
    def move(self, valeur : int):
        self._move = valeur

    @computed_field
    @property
    def attack(self) -> int:
        """
        The number of attack point.
        """
        return self._attack
    
    @attack.setter
    def attack(self, valeur : int):
        self._attack = valeur

    @computed_field
    @property
    def defense(self) -> int:
        """
        The number of defense point.
        """
        return self._defense
    
    @defense.setter
    def defense(self, valeur: int):
        self._defense = valeur

    @computed_field
    @property
    def range(self) -> int:
        """
        The number of range point, it represents it's attack range.
        """
        return self._range
    
    @range.setter
    def range(self, valeur: int):
        self._range = valeur
    
    @computed_field
    @property
    def posx(self) -> int:
        """
        His x position on the map.
        """
        return self._posx
    
    @posx.setter
    def posx(self, valeur: int):
        self._posx = valeur
    
    @computed_field
    @property
    def posy(self) -> int:
        """
        His y position on the map.
        """
        return self._posy
    
    @posy.setter
    def posy(self, valeur: int):
        self._posy = valeur
    

