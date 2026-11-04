from unittest.mock import MagicMock

from models.board.Grid import Grid
from models.board.Map import Map
from models.board.Tile import Tile
from models.entities.AbcEntity import AbcEntity
from models.entities.AbcPlayer import AbcPlayer
from models.entities.playerType.Player_base import PlayerBase


def sample_tiles():
    """Fixture fournissant une grille 2x2 de cartes Tile."""
    return [
        [Tile(walkable=True, spawn_monster=False, spawn_player=True), Tile(walkable=False, spawn_monster=False, spawn_player=False)],
        [Tile(walkable=True, spawn_monster=True, spawn_player=False), Tile(walkable=True, spawn_monster=False, spawn_player=True)]
    
    ]


def mock_monster() -> AbcEntity:
    """Fixture fournissant un mock d'Entity pour le monstre."""
    return MagicMock(spec=AbcEntity)


def player() -> AbcPlayer:
    """Fixture fournissant un mock d'Entity pour le player."""
    return PlayerBase(6,6,1,1,1,1,1,1,1,1,1)


def sample_map() -> Map:
    """Fixture fournissant une grille 2x2 de cartes Tile."""
    return Map(
        grid = Grid(sample_tiles(),mock_monster()),players=[player(),player()])