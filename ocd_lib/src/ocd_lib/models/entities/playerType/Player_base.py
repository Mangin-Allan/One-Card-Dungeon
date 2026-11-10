from ocd_lib.models.entities.AbcPlayer import AbcPlayer


class PlayerBase(AbcPlayer):
    """
    A basic player without skill.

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

    Methods:
        skill(self) -> None:
            This player has no skill.
    """
    def __init__(self, hp: int, max_hp: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, move_total: int, attack_total: int, defense_total: int):
        """
        Create a basic player.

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

        super().__init__(name="PlayerBase", hp=hp, move=move, max_hp=max_hp, attack=attack, defense=defense, range=range, posx=posx, posy=posy, move_total=move_total, attack_total=attack_total, defense_total=defense_total)

    def skill(self):
        """
        This player has no skill.

        Returns:
            None: This player has no skill.
        """
        return