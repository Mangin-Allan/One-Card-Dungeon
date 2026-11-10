from ocd_lib.models.board.Grid import Grid
from ocd_lib.models.board.Map import Map
from ocd_lib.models.board.Tile import Tile
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.models.entities.playerType.Player_base import PlayerBase


def make_monster(attack: int = 2, hp: int = 5, range: int = 1, move: int = 2, defense: int = 1) -> Monster:
    return Monster(hp=hp, move=move, attack=attack, defense=defense, range=range, posx=0, posy=0, name="Test monster")


def make_player(hp: int = 10, defense: int = 1) -> AbcPlayer:
    """A player with `defense` defense points. The position is set by the map."""
    return PlayerBase(hp, 10, 1, 1, defense, 1, 0, 0, 1, 1, defense)


def make_grid(rows: list[str], monster: Monster | None = None) -> Grid:
    """
    Draw a grid: 'M' monster spawn, 'P' player spawn, '#' wall, '.' floor.
    """
    tiles = [
        [
            Tile(walkable=char != "#", spawn_monster=char == "M", spawn_player=char == "P")
            for char in row
        ]
        for row in rows
    ]
    return Grid(tiles=tiles, monster=monster or make_monster())


def ascii_map(rows: list[str], players: list[AbcPlayer], monster: Monster | None = None) -> Map:
    """Build a map from a drawing. Players take the 'P' tiles in reading order."""
    return Map(make_grid(rows, monster), players)  # type: ignore -> AbcPlayer is an AbcEntity
