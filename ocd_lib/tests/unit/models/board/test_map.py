
from ctypes import ArgumentError

import pytest
from utils.create_map import sample_monster, sample_player

from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile


def test_nominal_player():
    grid = Grid([
        [Tile(True,True,False),Tile(True,False,False),Tile(True,False,True)],
        [Tile(True,True,False),Tile(False,False,False),Tile(False,False,False)]
    ], sample_monster())

    map = Map(grid,[sample_player()])

    assert map.players[0].posx == 2
    assert map.players[0].posy == 0
    assert len(map.players) == 1

def test_nominal_multiple_player():
    grid = Grid([
        [Tile(True,True,False),Tile(True,False,True),Tile(True,False,True)],
        [Tile(True,True,False),Tile(False,False,False),Tile(False,False,False)]
    ], sample_monster())

    map = Map(grid,[sample_player(),sample_player()])

    assert map.players[0].posx == 1
    assert map.players[0].posy == 0

    assert map.players[1].posx == 2
    assert map.players[1].posy == 0

    assert len(map.players) == 2

def test_nominal_more_player_tile():
    grid = Grid([
        [Tile(True,True,False),Tile(True,False,True),Tile(True,False,True)],
        [Tile(True,True,False),Tile(False,False,False),Tile(False,False,False)]
    ], sample_monster())

    map = Map(grid,[sample_player()])

    assert map.players[0].posx == 1
    assert map.players[0].posy == 0
    assert len(map.players) == 1

def test_nominal_monster():
    grid = Grid([
        [Tile(True,True,False),Tile(True,False,False),Tile(False,False,True)],
        [Tile(True,True,False),Tile(False,False,False),Tile(True,True,False)]
    ], sample_monster())

    map = Map(grid,[sample_player()])

    assert map.monsters[0].posx == 0
    assert map.monsters[0].posy == 0

    assert map.monsters[1].posx == 0
    assert map.monsters[1].posy == 1

    assert map.monsters[2].posx == 2
    assert map.monsters[2].posy == 1

def test_not_enough_player_tile():
    grid = Grid([
        [Tile(True,True,False),Tile(True,False,False),Tile(False,False,True)],
        [Tile(True,True,False),Tile(False,False,False),Tile(False,False,False)]
    ], sample_monster())

    with pytest.raises(ArgumentError):
        Map(grid,[sample_player(),sample_player()])