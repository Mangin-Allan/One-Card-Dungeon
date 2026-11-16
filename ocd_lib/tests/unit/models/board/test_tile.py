from ctypes import ArgumentError

import pytest

from ocd_lib.models.board.Tile import Tile


def test_a_tile_cannot_spawn_a_monster_and_a_player():
    with pytest.raises(ArgumentError):
        Tile(walkable=True, spawn_monster=True, spawn_player=True)


def test_a_tile_keeps_its_attributes():
    tile = Tile(walkable=False, spawn_monster=True, spawn_player=False)

    assert (tile.walkable, tile.spawn_monster, tile.spawn_player) == (False, True, False)
