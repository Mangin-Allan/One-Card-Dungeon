"""Pygame surfaces used to display entities."""

import pygame
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.services.Themes import Color
from ocd_lib.models.entities.AbcEntity import AbcEntity
from pygame.rect import Rect
from pygame.surface import Surface


class EntitySurface(Surface):
    """
    A surface that shows an entity of the game as a die: the pips are its hp, the die is tinted
    by its side (see MapSurface). It redraws itself when the entity changes.

    Attributes:
        liste (list[Rect]): Where the surface adds its rect each time it is redrawn.

    Methods:
        entity (property) -> AbcEntity:
            The entity shown.
        redraw(self) -> None:
            Draw the entity again from its current state.
        release(self) -> None:
            Stop following the entity (the screen goes away).
        die_image(entity: AbcEntity, color: Color) -> Surface:
            The die of an entity.
        die_of(hp: int, color: Color) -> Surface:
            The die of an entity from its hp, also drawn alone (the panel of the other player).
    """

    def __init__(self, entity: AbcEntity, liste: list[Rect], color: Color) -> None:
        """
        Create the surface of an entity and listen to its changes.

        Args:
            entity (AbcEntity): The entity shown.
            liste (list[Rect]): Where the rect of the surface is added after each redraw.
            color (Color): The tint of the die (added to the black die).
        """
        self._color = color
        image = self.die_image(entity, color)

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
        image = self.die_image(self._entity, self._color)
        self._draw(image)
        self.liste.append(self.get_rect())

    def release(self) -> None:
        """Stop following the entity: the screen that shows it goes away (the entity stays in the game)."""
        self._entity.remove_change_listener(self.redraw)

    @staticmethod
    def die_image(entity: AbcEntity, color: Color) -> Surface:
        """
        Build the die of an entity: the black die tinted by its side, with the pips of its hp.

        Args:
            entity (AbcEntity): The entity shown.
            color (Color): The tint of the die.

        Returns:
            Surface: The image of the die, transparent when the entity is dead.

        Raises:
            FileNotFoundError: If the die asset is missing.
            ValueError: If the hp of the entity is above 6 (no pips asset).
        """
        return EntitySurface.die_of(entity.hp, color)

    @staticmethod
    def die_of(hp: int, color: Color) -> Surface:
        """
        Build the die of an entity from its hp: the black die tinted by its side, with the pips of its hp.

        Args:
            hp (int): The hp of the entity.
            color (Color): The tint of the die.

        Returns:
            Surface: The image of the die, transparent when the entity is dead.

        Raises:
            FileNotFoundError: If the die asset is missing.
            ValueError: If the hp is above 6 (no pips asset).
        """
        manager = AssetManager.instance()
        dice = manager.get("dice_black")
        if dice is None:
            raise FileNotFoundError("Asset 'dice_black' was not found.")
        if hp <= 0:
            return Surface(dice.get_size(), pygame.SRCALPHA)
        pips = manager.get(f"pips_{hp}")
        if pips is None:
            raise ValueError("An entity's health points must be between 1 and 6.")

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