from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.AbcEntity import AbcEntity
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.models.entities.playerType.Player_base import PlayerBase


def sample_tiles():
    """Fixture fournissant une grille 2x2 de cartes Tile."""
    return [
        [Tile(walkable=True, spawn_monster=False, spawn_player=True), Tile(walkable=False, spawn_monster=False, spawn_player=False)],
        [Tile(walkable=True, spawn_monster=True, spawn_player=False), Tile(walkable=True, spawn_monster=False, spawn_player=True)]
    
    ]

def sample_tiles_bis():
    """Fixture fournissant une grille 2x2 de cartes Tile."""
    return [
        [Tile(walkable=True, spawn_monster=False, spawn_player=True), Tile(walkable=False, spawn_monster=False, spawn_player=False)],
        [Tile(walkable=True, spawn_monster=True, spawn_player=False), Tile(walkable=True, spawn_monster=False, spawn_player=True)],
        [Tile(walkable=False, spawn_monster=False, spawn_player=False), Tile(walkable=True, spawn_monster=False, spawn_player=True)]
    
    ]

def sample_monster() -> AbcEntity:
    """Fixture fournissant une Entity pour le monstre."""
    return Monster(6,2,1,1,2,0,0,"sample monster")


def sample_player() -> AbcPlayer:
    """Fixture fournissant une Entity pour le player."""
    return PlayerBase(6,6,2,1,1,2,0,0,2,1,1)

def sample_grid() -> Grid:
    return Grid(sample_tiles(), sample_monster())

def sample_grid_bis() -> Grid:
    return Grid(sample_tiles_bis(), sample_monster())
    


def sample_map() -> Map:
    """Fixture fournissant la map."""
    return Map(
        grid = sample_grid(),
        players=[sample_player(),sample_player()]
    )


def sample_board() -> Board:
    return Board(
        grids=[sample_grid(),sample_grid_bis()],
        players=[sample_player(),sample_player()]
    )

def close_player_map():
    return Map(
        grid=Grid(
            [[Tile(True,True,False),Tile(True,False,True)],
             [Tile(False,False,False),Tile(False,False,False)]],
            sample_monster()
        ),
        players=[sample_player()]
    )


def far_player_map():
    return Map(
        grid=Grid(
            [[Tile(True,True,False),Tile(True,False,False),Tile(True,False,True)],
             [Tile(False,False,False),Tile(True,False,False),Tile(True,False,False)],
             [Tile(False,False,False),Tile(False,False,False),Tile(True,False,False)]],
            sample_monster()
        ),
        players=[sample_player()]
    )