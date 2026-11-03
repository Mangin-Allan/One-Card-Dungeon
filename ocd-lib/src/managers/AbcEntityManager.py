from abc import ABC
from src.models.entities.AbcEntity import AbcEntity

class EntityManager(ABC):
    
    def takeDamage(self, degats_total: int, defense_totale: int, cible: AbcEntity) -> None:
        degats_finaux = degats_total // defense_totale
        cible.pv -= degats_finaux