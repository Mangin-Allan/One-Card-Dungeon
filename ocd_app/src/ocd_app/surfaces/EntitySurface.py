"""Pygame surfaces used to display entities."""

import pygame
from ocd_app.managers.AssetManager import AssetManager
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from pygame.surface import Surface


class EntitySurface(Surface):
    """
    A surface that shows an entity of the game as a die: the pips are its hp,
    green for a player and red for a monster. It redraws itself when the entity changes.

    Attributes:
        liste (list[pygame.Rect]): Where the surface adds its rect each time it is redrawn.

    Methods:
        entity (property) -> AbcEntity:
            The entity shown.
        redraw(self) -> None:
            Draw the entity again from its current state.
    """

    def __init__(self, entity: AbcEntity, liste: list[pygame.Rect]) -> None:
        """
        Create the surface of an entity and listen to its changes.

        Args:
            entity (AbcEntity): The entity shown.
            liste (list[pygame.Rect]): Where the rect of the surface is added after each redraw.
        """
        image = self._get_image(entity)

        super().__init__(image.get_size(), image.get_flags())
        self._entity = entity
        self.liste = liste
        self._draw(image)
        self._entity.add_change_listener(self.redraw)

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
        """
        Build the die of an entity: the black die tinted by its side, with the pips of its hp.

        Args:
            entity (AbcEntity): The entity shown.

        Returns:
            Surface: The image of the die, transparent when the entity is dead.

        Raises:
            FileNotFoundError: If the die asset is missing.
            ValueError: If the hp of the entity is above 6 (no pips asset).
        """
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
        """
        Replace the content of the surface by an image.

        Args:
            image (Surface): The image of the entity.
        """
        self.fill((0, 0, 0, 0))
        self.blit(image, (0, 0))