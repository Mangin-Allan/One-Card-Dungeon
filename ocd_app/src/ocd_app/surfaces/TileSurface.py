"""Pygame surfaces used to display tiles."""

from pygame.surface import Surface

from ocd_app.managers.AssetManager import AssetManager
from ocd_lib.models.board.Tile import Tile


class TileSurface(Surface):
    """A static surface that represents a tile."""

    def __init__(self, tile: Tile) -> None:
        folder_name = "walkable" if tile.walkable else "wall"
        image = AssetManager.instance().get_random_from_folder(folder_name)
        if image is None:
            raise FileNotFoundError(
                f"No asset found in the '{folder_name}' folder."
            )

        super().__init__(image.get_size(), image.get_flags())
        self.blit(image, (0, 0))
        self.tile = tile