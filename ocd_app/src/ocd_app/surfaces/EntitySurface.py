from pygame import Surface
from ocd_lib.models.entities.AbcEntity import AbcEntity

class EntitySurface(Surface):
    def __init__(self, entity: AbcEntity):
        self.entity = None