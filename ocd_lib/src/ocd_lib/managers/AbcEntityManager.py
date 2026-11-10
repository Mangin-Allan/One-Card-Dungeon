from abc import ABC

from ocd_lib.models.entities.AbcEntity import AbcEntity


class EntityManager(ABC):
    """
    Base class of the managers that handle the actions of entities.

    Attributes:
        None

    Methods:
        takeDamage(self, degats_total: int, defense_totale: int, cible: AbcEntity) -> None:
            Apply the damage to the target, reduced by its defense.
    """

    def takeDamage(self, degats_total: int, defense_totale: int, cible: AbcEntity) -> None:
        """
        Apply the damage to the target, reduced by its defense.
        The final damage is the total damage divided by the total defense.

        Args:
            degats_total (int): The total damage before the defense reduction.
            defense_totale (int): The total defense of the target.
            cible (AbcEntity): The entity that takes the damage.
        """
        degats_finaux = degats_total // defense_totale
        cible.hp -= degats_finaux