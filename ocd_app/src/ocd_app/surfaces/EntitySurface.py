"""Pygame surfaces used to display entities."""

import pygame
from ocd_app.managers.AssetManager import AssetManager
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from pygame.surface import Surface


class EntitySurface(Surface):
    """A surface that represents an entity in the game."""

    def __init__(self, entity: AbcEntity, liste: list[pygame.Rect]) -> None:
        image = self._get_image(entity)

        super().__init__(image.get_size(), image.get_flags())
        self._entity = entity
        self._entity.add_change_listener(self.redraw)
        self._draw(image)
        self.liste = liste

    @property
    def entity(self) -> AbcEntity:
        """Return the entity currently displayed by this surface."""
        return self._entity

    def redraw(self) -> None:
        """Redraw the surface using the current state of its entity."""
        image = self._get_image(self._entity)
        self._draw(image)
        self.liste.append(self.get_rect())

    @staticmethod
    def _get_image(entity: AbcEntity) -> Surface:
        manager = AssetManager.instance()
        dice = manager.get("dice_black")
        pips = manager.get(f"pips_{entity.hp}")
        if dice is None:
            raise FileNotFoundError("Asset 'dice_black' was not found.")
        if entity.hp <= 0:
            return Surface(dice.get_size(), pygame.SRCALPHA)
        pips = manager.get(f"pips_{entity.hp}")
        if pips is None:
            raise ValueError("An entity's health points must be between 1 and 6.")

        color = (0, 180, 0) if isinstance(entity, AbcPlayer) else (180, 0, 0)
        image = dice.copy()
        image.fill(color, special_flags=pygame.BLEND_RGB_ADD)
        image.blit(pips, (0, 0))
        return image

    def _draw(self, image: Surface) -> None:
        self.fill((0, 0, 0, 0))
        self.blit(image, (0, 0))