from ocd_lib.actions.player_actions.BarbarianAction import BarbarianAction
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


class Barbarian(AbcPlayer):
    """
    The barbarian player class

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
        skill(self, player: int) -> BarbarianAction:
            Give the action corresponding to the skill of the barbarian.
        endTurn(self) -> None:
            Reset the points of the turn to their base values.
        endLvl(self) -> None:
            Reset the player for the next level.
    """
    def __init__(self, hp: int, max_hp: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, move_total: int, attack_total: int, defense_total: int):
        """
        Create a barbarian.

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

        super().__init__(name="Barbarian", hp=hp, max_hp=max_hp, move=move, attack=attack, defense=defense, range=range, posx=posx, posy=posy, move_total=move_total, attack_total=attack_total, defense_total=defense_total)

    def skill(self, player: int) -> BarbarianAction:
        """
        Give the action corresponding to the skill of the barbarian.

        Args:
            player (int): The index of the barbarian on the map.

        Returns:
            BarbarianAction: The action corresponding to the skill of the barbarian.
        """
        return BarbarianAction(player)

    def endTurn(self) -> None:
        """Reset the points of the turn to their base values: the skill can be used again."""
        super().endTurn()
        self.skill_available = True

    def endLvl(self) -> None:
        """Reset the player for the next level."""
        super().endLvl()
