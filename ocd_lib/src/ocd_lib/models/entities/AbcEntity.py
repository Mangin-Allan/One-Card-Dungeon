from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Self

from pydantic import BaseModel, PrivateAttr, computed_field


class AbcEntity(ABC,BaseModel):
    """
    A class that represents an live entity in the game.

    Attributes:
        hp (int): The health point of the entity.
        move (int): The number of move point, it represents its move range.
        attack (int): The number of attack point.
        defense (int): The number of defense point.
        range (int): The number of range point, it represents its attack range.
        posx (int): Its x position on the map.
        posy (int): Its y position on the map.

    Methods:
        None      
    """

    _name: str = PrivateAttr()
    _hp: int = PrivateAttr()
    _move: int = PrivateAttr()
    _attack: int = PrivateAttr()
    _defense: int = PrivateAttr()
    _range: int = PrivateAttr()
    _posx: int = PrivateAttr()
    _posy: int = PrivateAttr()
    _change_listeners: list[Callable[[], None]] = PrivateAttr(
        default_factory=lambda: list[Callable[[], None]]()
    )

    def add_change_listener(self, listener: Callable[[], None]) -> None:
        """Register a callback called after one of the entity values changes."""
        self._change_listeners.append(listener)

    def remove_change_listener(self, listener: Callable[[], None]) -> None:
        """Unregister a previously registered change callback."""
        if listener in self._change_listeners:
            self._change_listeners.remove(listener)

    def _notify_change(self) -> None:
        for listener in tuple(self._change_listeners):
            listener()

    def copy_for_simulation(self) -> Self:
        """
        Copy the entity to play a move in advance (the bot), without its change listeners:
        a simulated move must not redraw the screen.

        Returns:
            Self: A copy of the same class, with the same values and no listener.
        """
        clone = self.model_copy()
        clone._change_listeners = []
        return clone
    

    @abstractmethod
    def __init__(self, name: str, hp: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int):
        """
        Base creator of the entity.

        Args:
            hp (int): The health point of the entity.
            move (int): The number of move point, it represents its move range.
            attack (int): The number of attack point.
            defense (int): The number of defense point.
            range (int): The number of range point, it represents its attack range.
            posx (int): Its x position on the map.
            posy (int): Its y position on the map.
        
        """
        super().__init__()

        self.name = name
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

        Returns:
            int: The health point of the entity.
        """
        return self._hp
    
    @hp.setter
    def hp(self, valeur: int):
        self._hp = valeur
        self._notify_change()
    
    @computed_field
    @property
    def move(self) -> int:
        """
        The number of move point, it represents its move range.

        Returns:
            int: The number of move point, it represents its move range.
        """
        return self._move
    
    @move.setter
    def move(self, valeur : int):
        self._move = valeur
        self._notify_change()

    @computed_field
    @property
    def attack(self) -> int:
        """
        The number of attack point.

        Returns:
            int: The number of attack point.
        """
        return self._attack
    
    @attack.setter
    def attack(self, valeur : int):
        self._attack = valeur
        self._notify_change()

    @computed_field
    @property
    def defense(self) -> int:
        """
        The number of defense point.

        Returns:
            int: The number of defense point.
        """
        return self._defense
    
    @defense.setter
    def defense(self, valeur: int):
        self._defense = valeur
        self._notify_change()

    @computed_field
    @property
    def range(self) -> int:
        """
        The number of range point, it represents its attack range.

        Returns:
            int: The number of range point, it represents its attack range.
        """
        return self._range
    
    @range.setter
    def range(self, valeur: int):
        self._range = valeur
        self._notify_change()
    
    @computed_field
    @property
    def posx(self) -> int:
        """
        Its x position on the map.

        Returns:
            int: Its x position on the map.
        """
        return self._posx
    
    @posx.setter
    def posx(self, valeur: int):
        self._posx = valeur
        self._notify_change()
    
    @computed_field
    @property
    def posy(self) -> int:
        """
        Its y position on the map.

        Returns:
            int: Its y position on the map.
        """
        return self._posy
    
    @posy.setter
    def posy(self, valeur: int):
        self._posy = valeur
        self._notify_change()

    @computed_field
    @property
    def name(self) -> str:
        return self._name
    
    @name.setter
    def name(self, valeur: str):
        self._name = valeur
        self._notify_change()
