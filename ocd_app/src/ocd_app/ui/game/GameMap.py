"""The map of the game screen: the level scaled to its rectangle, with the zones of the player."""

from __future__ import annotations

import math

import pygame
from ocd_app.services.Themes import Color, Theme
from ocd_app.surfaces.MapSurface import MapSurface
from ocd_app.ui.Node import Node
from ocd_app.view_models.game.model.BoardInfo import BoardInfo
from ocd_app.view_models.GameViewModel import GameViewModel
from pygame.event import Event
from pygame.rect import Rect
from pygame.surface import Surface

VeilKey = tuple[tuple[int, int], Color, Color | None]


class GameMap(Node):
    """
    The map of the level, scaled to its rectangle (given by BoardArea), with see-through veils over
    the zones of the player: green where they can move, red over the monsters they can attack.
    A left click on a tile plays it (see GameCommands.click_tile).

    The map is drawn once in a surface (MapSurface). When an entity moves or loses hp, only its
    tiles are drawn again, and only they are pushed to the screen, with the tiles whose veil
    changed. The map is made again when the level changes while the screen is shown (multiplayer).

    Attributes:
        VEIL_ALPHA (int): The opacity of the veils over the tiles.
        VEIL_BORDER_ALPHA (int): The opacity of the border of a tile of the move zone.
        VEIL_THICK_BORDER (int): The frame of the monsters in range, which are red like their veil.
        view_model (GameViewModel): The game.
        surface (MapSurface): The map at the size of its pictures.

    Methods:
        natural_size (property) -> tuple[int, int]:
            The size of the map, before it is scaled.
        tile_at(self, position: tuple[int, int]) -> tuple[int, int] | None:
            The tile under a position of the screen.
        tile_rect(self, column: int, row: int) -> Rect:
            Where a tile is on the screen.
        release(self) -> None:
            Stop following the entities of the game (the screen goes away).
    """

    interactive = True
    VEIL_ALPHA = 90
    VEIL_BORDER_ALPHA = 200
    VEIL_THICK_BORDER = 4

    def __init__(self, theme: Theme, view_model: GameViewModel) -> None:
        """
        Create the map of the current level.

        Args:
            theme (Theme): The colors of the veils.
            view_model (GameViewModel): The game: its map, what the map shows, and the clicks on the tiles.
        """
        super().__init__()
        self.theme = theme
        self.view_model = view_model
        self._redrawn: list[Rect] = []  # filled by the entities when they change (see MapSurface)
        self.surface = self._new_surface()
        self._scaled: Surface = self.surface
        self._veils: dict[VeilKey, Surface] = {}
        self._board: BoardInfo = view_model.screen.board_info.value
        self.bind(view_model.screen.board_info, self.show)

    def _new_surface(self) -> MapSurface:
        vm = self.view_model
        return MapSurface(vm.context.current_map, vm.context.level, self._redrawn, vm.context.player_index)

    @property
    def natural_size(self) -> tuple[int, int]:
        """The size of the map, before it is scaled to the screen."""
        return self.surface.get_size()

    def show(self, board: BoardInfo) -> None:
        """
        Show the map as the game is now: the tiles of the entities that changed, and the veils.

        Args:
            board (BoardInfo): What the map shows.
        """
        previous, self._board = self._board, board
        if board.level != previous.level:
            self._change_level()
            return
        dirty: list[Rect] = []
        if board.entities != previous.entities:
            dirty.extend(self._screen_rect(rect) for rect in self.surface.draw_changed())
            self._redrawn.clear()
            self._scale()
        veiled = (board.move_zone ^ previous.move_zone) | (board.attack_zone ^ previous.attack_zone)
        dirty.extend(self.tile_rect(column, row) for column, row in veiled)
        root = self.root
        if root is not None and self.visible:
            for rect in dirty:  # a few tiles of a large surface (see the README: add_dirty)
                root.add_dirty(rect)

    def _change_level(self) -> None:
        """The game went to the next level: its map takes the place of the previous one."""
        size = self.surface.get_size()
        self.surface.release()
        self.surface = self._new_surface()
        if self.surface.get_size() != size and self.parent is not None:
            self.parent.invalidate_layout()  # another size: placed again, with the panel under it
        self._scale()
        self.invalidate()

    def on_arranged(self) -> None:
        self._scale()

    def _scale(self) -> None:
        width, height = self.rect.size
        if width <= 0 or height <= 0:
            return
        size = (width, height)
        self._scaled = self.surface if size == self.surface.get_size() else pygame.transform.scale(self.surface, size)

    def tile_at(self, position: tuple[int, int]) -> tuple[int, int] | None:
        """
        The tile under a position of the screen.

        Args:
            position (tuple[int, int]): The position, in screen pixels.

        Returns:
            tuple[int, int] | None: The column and the row of the tile, None outside the map.
        """
        if not self.rect.collidepoint(position):
            return None
        columns, rows = self.view_model.info.grid_size
        if columns <= 0 or rows <= 0 or self.rect.width <= 0 or self.rect.height <= 0:
            return None
        column = int((position[0] - self.rect.left) * columns / self.rect.width)
        row = int((position[1] - self.rect.top) * rows / self.rect.height)
        return min(columns - 1, max(0, column)), min(rows - 1, max(0, row))

    def tile_rect(self, column: int, row: int) -> Rect:
        """
        Where a tile is on the screen, the inverse of tile_at.

        Args:
            column (int): The column of the tile.
            row (int): The row of the tile.

        Returns:
            Rect: The tile, in screen pixels.
        """
        columns, rows = self.view_model.info.grid_size
        width, height = self.rect.size
        left = self.rect.left + round(column * width / columns)
        top = self.rect.top + round(row * height / rows)
        right = self.rect.left + round((column + 1) * width / columns)
        bottom = self.rect.top + round((row + 1) * height / rows)
        return Rect(left, top, right - left, bottom - top)

    def _screen_rect(self, rect: Rect) -> Rect:
        """A region of the map surface on the screen, one pixel larger: the scaling rounds the edges."""
        map_width, map_height = self.surface.get_size()
        scale_x = self.rect.width / map_width
        scale_y = self.rect.height / map_height
        left = self.rect.left + math.floor(rect.left * scale_x) - 1
        top = self.rect.top + math.floor(rect.top * scale_y) - 1
        right = self.rect.left + math.ceil(rect.right * scale_x) + 1
        bottom = self.rect.top + math.ceil(rect.bottom * scale_y) + 1
        return Rect(left, top, right - left, bottom - top).clip(self.rect)

    def handle_event(self, event: Event) -> bool:
        """A left click plays the tile under the mouse."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            tile = self.tile_at(event.pos)
            if tile is not None:
                self.view_model.commands.click_tile(*tile)
            return True
        return False

    def release(self) -> None:
        """Stop following the entities of the game: the screen goes away, the game goes on."""
        self.surface.release()

    def draw(self, surface: Surface) -> None:
        surface.blit(self._scaled, self.rect)
        theme = self.theme
        for column, row in self._board.move_zone:
            self._draw_veil(surface, self.tile_rect(column, row), theme.VERT_ZONE, None)
        for column, row in self._board.attack_zone:
            self._draw_veil(surface, self.tile_rect(column, row), theme.ROUGE_HORREUR, theme.ROUGE_HORREUR_CLAIR)

    def _draw_veil(self, surface: Surface, rect: Rect, color: Color, border: Color | None) -> None:
        """A see-through veil of a color over a tile: a thin border of its color, or a thick one of another."""
        key: VeilKey = (rect.size, color, border)
        veil = self._veils.get(key)
        if veil is None:
            veil = Surface(rect.size, pygame.SRCALPHA)
            veil.fill((*color, self.VEIL_ALPHA))
            if border is None:
                pygame.draw.rect(veil, (*color, self.VEIL_BORDER_ALPHA), veil.get_rect(), 1)
            else:
                pygame.draw.rect(veil, (*border, 255), veil.get_rect(), self.VEIL_THICK_BORDER)
            self._veils[key] = veil
        surface.blit(veil, rect)
