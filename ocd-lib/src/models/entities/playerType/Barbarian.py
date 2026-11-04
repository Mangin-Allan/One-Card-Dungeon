from models.entities.AbcPlayer import AbcPlayer


class Barbarian(AbcPlayer):
    """
    The barbarian player class

    Attributes:
        hp (int): The health point of the player.
        move (int): The number of move point, it represents it's move range.
        attack (int): The number of attack point.
        defense (int): The number of defense point.
        range (int): The number of range point, it represents it's attack range.
        posx (int): His x position on the map.
        posy (int): His y position on the map.
        move_total (int): The remaining move point, including the base points and extra points
        attack_total (int): The remaining attack point, including the base points and extra points
        defense_total (int): The remaining defense point, including the base points and extra points
        max_hp (int): The maximum health point of the player.

    Methods:
        skill(self) -> IAction:
            Give the action corresponding to the skill of the barbarian.
    """
    def __init__(self, hp: int, max_hp: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, move_total: int, attack_total: int, defense_total: int):
        """
        Creata a barbarian.

        Args:
            hp (int): The health point of the player.
            move (int): The number of move point, it represents it's move range.
            attack (int): The number of attack point.
            defense (int): The number of defense point.
            range (int): The number of range point, it represents it's attack range.
            posx (int): His x position on the map.
            posy (int): His y position on the map.
            move_total (int): The remaining move point, including the base points and extra points.
            attack_total (int): The remaining attack point, including the base points and extra points.
            defense_total (int): The remaining defense point, including the base points and extra points.
            max_hp (int): The maximum health point of the player.
        
        """

        super().__init__(hp=hp, max_hp=max_hp, move=move, attack=attack, defense=defense, range=range, posx=posx, posy=posy, move_total=move_total, attack_total=attack_total, defense_total=defense_total)

    def skill(self):
        """
        Give the action corresponding to the skill of the barbarian.
        
        Returns:
            IAction: The action corresponding to the skill of the barbarian.
        """
        return