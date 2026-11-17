"""Pygame surfaces used to display tiles."""

from random import Random

from ocd_app.managers.AssetManager import AssetManager
from ocd_lib.models.board.Tile import Tile
from pygame.surface import Surface


class TileSurface(Surface):
    """
    A static surface that shows a tile: stairs on the player spawn, a floor or a wall.

    The style changes with the level (brown on even levels, dark brown on odd ones),
    and the floor is picked at random among four variants.

    Attributes:
        tile (Tile): The tile shown.
    """

    def __init__(self, tile: Tile, lvl: int, rng: Random) -> None:
        """
        Create the surface of a tile from its asset.

        Args:
            tile (Tile): The tile shown.
            lvl (int): The level of the map, which chooses the style.
            rng (Random): Chooses the floor variant.

        Raises:
            FileNotFoundError: If the asset of the tile is missing.
        """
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