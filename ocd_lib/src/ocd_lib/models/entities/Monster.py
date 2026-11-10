from ocd_lib.models.entities.AbcEntity import AbcEntity


class Monster(AbcEntity):
    """
    A class that represents a monster in the game.

    Attributes:
        hp (int): The health point of the monster.
        move (int): The number of move point, it represents its move range.
        attack (int): The number of attack point.
        defense (int): The number of defense point.
        range (int): The number of range point, it represents its attack range.
        posx (int): Its x position on the map.
        posy (int): Its y position on the map.
        name (str): The name of the monster.

    Methods:
        None 
    """


    def __init__(self, hp: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, name: str):
        """
        Create a monster.

        Args:
            hp (int): The health point of the monster.
            move (int): The number of move point, it represents its move range.
            attack (int): The number of attack point.
            defense (int): The number of defense point.
            range (int): The number of range point, it represents its attack range.
            posx (int): Its x position on the map.
            posy (int): Its y position on the map.
            name (str): The name of the monster.
        
        """

        super().__init__(name=name, hp=hp, move=move, attack=attack, defense=defense, range=range, posx=posx, posy=posy)
    
 