from abc import abstractmethod

from ocd_lib.actions.interfaces.ISkillAction import ISkillAction
from ocd_lib.models.entities.AbcEntity import AbcEntity
from pydantic import PrivateAttr, computed_field


class AbcPlayer(AbcEntity):
    """
    A class that represents a player in the game.

    Attributes:
        hp (int): The health point of the player.
        move (int): The number of move point, it represents its move range.
        attack (int): The number of attack point.
        defense (int): The number of defense point.
        range (int): The number of range point, it represents its attack range.
        posx (int): Its x position on the map.
        posy (int): Its y position on the map.
        move_total (int): The remaining move point, including the base points and extra points.
        attack_total (int): The remaining attack point, including the base points and extra points.
        defense_total (int): The remaining defense point, including the base points and extra points.
        max_hp (int): The maximum health point of the player.
        range_total (int): The range of this turn, including the base points and extra points.
        skill_available (bool): Whether the skill can still be used.

    Methods:
        skill(self, player: int) -> ISkillAction | None:
            Give the corresponding skill action, or None if it doesn't have one.
        endTurn(self) -> None:
            Reset the points of the turn to their base values.
        endLvl(self) -> None:
            Reset the player for the next level.
    """
    
    _move_total: int = PrivateAttr()
    _attack_total: int = PrivateAttr()
    _defense_total: int = PrivateAttr()
    _range_total: int = PrivateAttr()
    _max_hp: int = PrivateAttr()
    _skill_available: bool = PrivateAttr(default=True)
    _dices: tuple[int,int,int] = PrivateAttr((0,0,0))

    def __init__(self, name: str, hp: int, max_hp: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, move_total: int, attack_total: int, defense_total: int):
        """
        Create a player.

        Args:
            hp (int): The health point of the player.
            max_hp (int): The maximum health point of the player.
            move (int): The number of move point, it represents its move range.
            attack (int): The number of attack point.
            defense (int): The number of defense point.
            range (int): The number of range point, it represents its attack range.
            posx (int): Its x position on the map.
            posy (int): Its y position on the map.
            move_total (int): The remaining move point, including the base points and extra points.
            attack_total (int): The remaining attack point, including the base points and extra points.
            defense_total (int): The remaining defense point, including the base points and extra points.
        """
        
        super().__init__(name=name, hp=hp, move=move, attack=attack, defense=defense, range=range, posx=posx, posy=posy)
        
        self.move_total = move_total
        self.attack_total = attack_total
        self.defense_total = defense_total
        self.max_hp = max_hp
        self.range_total = range

    @abstractmethod
    def skill(self, player: int) -> ISkillAction | None:
        """
        Give the corresponding skill action of the player, or None if it doesn't have one.

        Args:
            player (int): The index of the player on the map, given to the action.

        Returns:
            ISkillAction|None: The action of the player or None.
        """

    @abstractmethod
    def endTurn(self) -> None:
        """
        Reset the move, attack, defense and range points to their base values.
        A player whose skill comes back each turn makes it available again.
        """
        self.move_total = self.move
        self.attack_total = self.attack
        self.defense_total = self.defense
        self.range_total = self.range

    @abstractmethod
    def endLvl(self) -> None:
        """
        Reset the player for the next level, like at the end of a turn.
        A player whose skill comes back each level makes it available again.
        """
        self.endTurn()


    @computed_field
    @property
    def move_total(self) -> int:
        """
        The remaining move point, including the base points and extra points.

        Returns:
            int: The remaining move point, including the base points and extra points.
        """
        return self._move_total
    
    @move_total.setter
    def move_total(self, valeur: int):
        self._move_total = valeur
        self._notify_change()

    @computed_field
    @property
    def attack_total(self) -> int:
        """
        The remaining attack point, including the base points and extra points.

        Returns:
            int: The remaining attack point, including the base points and extra points.
        """
        return self._attack_total
    
    @attack_total.setter
    def attack_total(self, valeur: int):
        self._attack_total = valeur
        self._notify_change()

    @computed_field
    @property
    def defense_total(self) -> int:
        """
        The remaining defense point, including the base points and extra points.

        Returns:
            int: The remaining defense point, including the base points and extra points.
        """
        return self._defense_total
    
    @defense_total.setter
    def defense_total(self, valeur: int):
        self._defense_total = valeur
        self._notify_change()
    
    @property
    def range_total(self) -> int:
        """
        The range of this turn, including the base points and extra points (the ranger's skill).

        Returns:
            int: The range of this turn.
        """
        return self._range_total

    @range_total.setter
    def range_total(self, valeur: int):
        self._range_total = valeur
        self._notify_change()

    @computed_field
    @property
    def skill_available(self) -> bool:
        """
        Whether the skill of the player can still be used.

        Returns:
            bool: True if the skill can be used, False otherwise.
        """
        return self._skill_available

    @skill_available.setter
    def skill_available(self, valeur: bool):
        self._skill_available = valeur

    @computed_field
    @property
    def max_hp(self) -> int:
        """
        The maximum health point of the player.

        Returns:
            int: The maximum health point of the player.
        """
        return self._max_hp
    
    @max_hp.setter
    def max_hp(self, valeur: int):
        self._max_hp = valeur

    
    @computed_field
    @property
    def dices(self) -> tuple[int,int,int]:
        """
        The dices of the player.

        Returns:
            tuple[int,int,int]: A tuple represeting the 3 dices.
        """
        return self._dices
    
    @dices.setter
    def dices(self, valeur: tuple[int,int,int]):
        self._dices = valeur
