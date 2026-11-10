"""Pygame surface used to display a complete map."""

from ocd_app.surfaces.EntitySurface import EntitySurface
from ocd_app.surfaces.TileSurface import TileSurface
from ocd_lib.models.board.Map import Map
from pygame.surface import Surface


class MapSurface(Surface):
    """A surface containing all tile and entity surfaces of a map."""

    def __init__(self, game_map: Map, lvl: int) -> None:
        if not game_map.grid.tiles or not game_map.grid.tiles[0]:
            raise ValueError("A map must contain at least one tile.")
        self.lvl = lvl
        self._map = game_map
        self.tile_surfaces = [
            [TileSurface(tile, lvl) for tile in row] for row in game_map.grid.tiles
        ]
        self.entity_surfaces = [
            *(EntitySurface(entity) for entity in game_map.monsters),
            *(EntitySurface(entity) for entity in game_map.players),
        ]

        tile_size = self.tile_surfaces[0][0].get_size()
        if any(
            tile_surface.get_size() != tile_size
            for row in self.tile_surfaces
            for tile_surface in row
        ):
            raise ValueError("All tile surfaces must have the same size.")

        width = len(self.tile_surfaces[0]) * tile_size[0]
        height = len(self.tile_surfaces) * tile_size[1]
        super().__init__((width, height))
        self.draw()

    @property
    def map(self) -> Map:
        """Return the map displayed by this surface."""
        return self._map

    def draw(self) -> None:
        """Draw every tile and entity at its current map position."""
        self.fill((0, 0, 0, 0))

        tile_width, tile_height = self.tile_surfaces[0][0].get_size()
        for row_index, row in enumerate(self.tile_surfaces):
            for column_index, tile_surface in enumerate(row):
                self.blit(
                    tile_surface,
                    (column_index * tile_width, row_index * tile_height),
                )

        for entity_surface in self.entity_surfaces:
            entity = entity_surface.entity
            self.blit(
                entity_surface,
                (entity.posx * tile_width, entity.posy * tile_height),
            )