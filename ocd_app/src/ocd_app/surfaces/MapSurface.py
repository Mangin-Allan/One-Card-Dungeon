"""Pygame surface used to display a complete map."""

from random import Random

from ocd_app.services.Themes import Theme
from ocd_app.surfaces.EntitySurface import EntitySurface
from ocd_app.surfaces.TileSurface import TileSurface
from ocd_lib.models.board.Map import Map
from pygame.rect import Rect
from pygame.surface import Surface


class MapSurface(Surface):
    """
    A surface containing all tile and entity surfaces of a map.

    Attributes:
        lvl (int): The level of the map, which chooses the tile style.
        tile_surfaces (list[list[TileSurface]]): One surface per tile, by row then column.
        entity_surfaces (list[EntitySurface]): One surface per monster and player.

    Methods:
        map (property) -> Map:
            The map shown.
        draw(self) -> None:
            Draw every tile and entity.
        draw_changed(self) -> list[Rect]:
            Redraw only the tiles of the entities that moved or changed.
        release(self) -> None:
            Stop following the entities (the screen goes away).
    """

    def __init__(self, game_map: Map, lvl: int, changed: list[Rect], local_player: int = 0) -> None:
        """
        Create the surfaces of the tiles and the entities, then draw the whole map.

        Args:
            game_map (Map): The map shown.
            lvl (int): The level of the map, which chooses the tile style.
            changed (list[Rect]): Given to the entity surfaces, which add their rect when redrawn.
            local_player (int): The index of the player of this screen, shown green; the other one is blue.

        Raises:
            ValueError: If the map has no tile, or the tiles do not have the same size.
        """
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
            *(EntitySurface(entity, changed, Theme.DE_MONSTRE) for entity in game_map.monsters),
            # each player sees themself green and the other player blue
            *(
                EntitySurface(entity, changed, Theme.DE_JOUEUR if index == local_player else Theme.DE_PARTENAIRE)
                for index, entity in enumerate(game_map.players)
            ),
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

    def draw_changed(self) -> list[Rect]:
        """Redraw only the tiles affected by changed entities."""
        tile_width, tile_height = self.tile_surfaces[0][0].get_size()
        changed_rects: list[Rect] = []

        for entity_surface in self.entity_surfaces:
            entity = entity_surface.entity
            state = (entity.hp, entity.posx, entity.posy)
            entity_id = id(entity)
            previous_state = self._entity_states[entity_id]
            if state == previous_state:
                continue

            old_rect = Rect(
                previous_state[1] * tile_width,
                previous_state[2] * tile_height,
                tile_width,
                tile_height,
            )
            new_rect = Rect(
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

    def release(self) -> None:
        """Stop following the entities: the screen that shows the map goes away (the game goes on)."""
        for entity_surface in self.entity_surfaces:
            entity_surface.release()

    def _draw_tile_at(self, column: int, row: int) -> None:
        """
        Draw again one tile, if the position is on the map.

        Args:
            column (int): The column of the tile.
            row (int): The row of the tile.
        """
        if 0 <= row < len(self.tile_surfaces) and 0 <= column < len(
            self.tile_surfaces[row]
        ):
            tile_size = self.tile_surfaces[row][column].get_size()
            self.blit(
                self.tile_surfaces[row][column],
                (column * tile_size[0], row * tile_size[1]),
            )