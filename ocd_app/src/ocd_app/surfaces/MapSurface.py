"""Pygame surface used to display a complete map."""

from random import Random

import pygame
from ocd_app.surfaces.EntitySurface import EntitySurface
from ocd_app.surfaces.TileSurface import TileSurface
from ocd_lib.models.board.Map import Map
from pygame.surface import Surface


class MapSurface(Surface):
    """A surface containing all tile and entity surfaces of a map."""

    def __init__(self, game_map: Map, lvl: int, changed: list[pygame.Rect]) -> None:
        if not game_map.grid.tiles or not game_map.grid.tiles[0]:
            raise ValueError("A map must contain at least one tile.")
        self.lvl = lvl
        self._map = game_map
        # Seeded by the level: the same level always gets the same floor variants,
        # even when the view is created again (resize, pause and resume).
        rng = Random(lvl)
        self.tile_surfaces = [
            [TileSurface(tile, lvl, rng) for tile in row] for row in game_map.grid.tiles
        ]
        self.entity_surfaces = [
            *(EntitySurface(entity, changed) for entity in game_map.monsters),
            *(EntitySurface(entity, changed) for entity in game_map.players),
        ]
        self._entity_states = {
            id(entity_surface.entity): (
                entity_surface.entity.hp,
                entity_surface.entity.posx,
                entity_surface.entity.posy,
            )
            for entity_surface in self.entity_surfaces
        }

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

    def draw_changed(self) -> list[pygame.Rect]:
        """Redraw only the tiles affected by changed entities."""
        tile_width, tile_height = self.tile_surfaces[0][0].get_size()
        changed_rects: list[pygame.Rect] = []

        for entity_surface in self.entity_surfaces:
            entity = entity_surface.entity
            state = (entity.hp, entity.posx, entity.posy)
            entity_id = id(entity)
            previous_state = self._entity_states[entity_id]
            if state == previous_state:
                continue

            old_rect = pygame.Rect(
                previous_state[1] * tile_width,
                previous_state[2] * tile_height,
                tile_width,
                tile_height,
            )
            new_rect = pygame.Rect(
                entity.posx * tile_width,
                entity.posy * tile_height,
                tile_width,
                tile_height,
            )
            for rect in (old_rect, new_rect):
                self._draw_tile_at(rect.x // tile_width, rect.y // tile_height)
            self.blit(entity_surface, new_rect.topleft)
            changed_rects.append(old_rect.union(new_rect))
            self._entity_states[entity_id] = state

        return changed_rects

    def _draw_tile_at(self, column: int, row: int) -> None:
        if 0 <= row < len(self.tile_surfaces) and 0 <= column < len(
            self.tile_surfaces[row]
        ):
            tile_size = self.tile_surfaces[row][column].get_size()
            self.blit(
                self.tile_surfaces[row][column],
                (column * tile_size[0], row * tile_size[1]),
            )