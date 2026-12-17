from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest
from ocd_app.managers.AssetManager import AssetManager
from ocd_app.surfaces.MapSurface import MapSurface
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.Monster import Monster

ASSETS = Path(__file__).resolve().parents[3] / "assets"


@pytest.fixture(autouse=True)
def assets() -> Iterator[None]:
    pygame.init()
    pygame.display.set_mode((1, 1))
    AssetManager.instance(ASSETS)
    yield
    pygame.quit()


def build_map() -> Map:
    floor = [Tile(True, False, False) for _ in range(6)]
    tiles = [floor[:3], floor[3:], [Tile(True, False, True), Tile(False, False, False), Tile(True, False, False)]]
    return Map(grid=Grid(tiles=tiles, monster=Monster(5, 2, 2, 1, 1, 2, 2, "orc")),
               players=[PlayerFactory.create_default("PlayerBase")])


def pixels(surface: pygame.Surface) -> bytes:
    return pygame.image.tobytes(surface, "RGB")


def test_the_same_level_always_gets_the_same_floor_tiles() -> None:
    game_map = build_map()

    first = MapSurface(game_map, 0, [])
    second = MapSurface(game_map, 0, [])

    assert pixels(first) == pixels(second)
