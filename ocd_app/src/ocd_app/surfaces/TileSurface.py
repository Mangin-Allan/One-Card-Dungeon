"""Pygame surfaces used to display tiles."""

from random import Random

from ocd_app.managers.AssetManager import AssetManager
from ocd_lib.models.board.Tile import Tile
from pygame.surface import Surface


class TileSurface(Surface):
    """A static surface that represents a tile."""

    def __init__(self, tile: Tile, lvl: int, rng: Random) -> None:
        asset_manager = AssetManager.instance()
        if tile.spawn_player:
            asset_name = "stairs_dark_brown" if lvl % 2 else "stairs_brown"
        elif tile.walkable:
            prefix = "floor_dark_brown" if lvl % 2 else "floor_brown" 
            asset_names = [f"{prefix}_{number:02d}" for number in range(1, 5)]
            asset_name = rng.choice(asset_names)
        else:
            asset_name = "wall_bricks" if lvl % 2 else "wall_square"

        image = asset_manager.get(asset_name)
        if image is None:
            raise FileNotFoundError(f"No asset found for tile: {asset_name}.")

        super().__init__(image.get_size(), image.get_flags())
        self.blit(image, (0, 0))
        self.tile = tile