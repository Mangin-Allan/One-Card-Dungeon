"""Pygame surfaces used to display entities."""

from pygame.surface import Surface

from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_app.managers.AssetManager import AssetManager


class EntitySurface(Surface):
    """A surface that represents an entity in the game."""

    def __init__(self, entity: AbcEntity) -> None:
        image = self._get_image(entity)
        if image is None:
            raise FileNotFoundError(f"No asset found for entity '{entity.name}'.")

        super().__init__(image.get_size(), image.get_flags())
        self._entity = entity
        self._entity.add_change_listener(self.redraw)
        self._draw(image)

    @property
    def entity(self) -> AbcEntity:
        """Return the entity currently displayed by this surface."""
        return self._entity

    def redraw(self) -> None:
        """Redraw the surface using the current state of its entity."""
        image = self._get_image(self._entity)
        if image is None:
            raise FileNotFoundError(
                f"No asset found for entity '{self._entity.name}'."
            )
        self._draw(image)

    @staticmethod
    def _get_image(entity: AbcEntity) -> Surface | None:
        return AssetManager.instance().get(entity.name)

    def _draw(self, image: Surface) -> None:
        self.blit(image, (0, 0))