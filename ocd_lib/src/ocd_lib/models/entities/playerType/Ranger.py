from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.models.entities.AbcPlayer import AbcPlayer


class Ranger(AbcPlayer):
    """
    The ranger player class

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
        skill(self, player: int, energy_dice_index: int = 0) -> RangerAction:
            Give the action corresponding to the skill of the ranger.
        endTurn(self) -> None:
            Reset the points of the turn to their base values.
        endLvl(self) -> None:
            Reset the player for the next level.
    """
    def __init__(self, hp: int, max_hp: int, move: int, attack: int, defense: int, range: int, posx: int, posy: int, move_total: int, attack_total: int, defense_total: int):
        """
        Create a ranger.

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
        
        super().__init__(name="Ranger",hp=hp, max_hp=max_hp, move=move, attack=attack, defense=defense, range=range, posx=posx, posy=posy, move_total=move_total, attack_total=attack_total, defense_total=defense_total)

    def skill(self, player: int, energy_dice_index: int = 0) -> RangerAction:
        """
        Give the action corresponding to the skill of the ranger.

        Args:
            player (int): The index of the ranger on the map.
            energy_dice_index (int): The index of the die added to the range.

        Returns:
            RangerAction: The action adding the die to the range instead of the move.
        """
        return RangerAction(player, energy_dice_index)

    def endTurn(self) -> None:
        """Reset the points of the turn to their base values."""
        super().endTurn()

    def endLvl(self) -> None:
        """Reset the player for the next level: the skill can be used again."""
        super().endLvl()
        self.skill_available = True
