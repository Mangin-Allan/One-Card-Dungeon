
from unittest.mock import MagicMock

from actions.DefinedRollDiceAction import DefinedRollDiceAction
from actions.RollDiceAction import RollDiceAction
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


def test_defined_roll_dice():
    map = sample_map()
    player = map.players[0]
    move_list = [1,2,6]
    attack_list = [6,2,1]
    defense_list = [3,6,1]

    action = DefinedRollDiceAction(0,move_list,attack_list,defense_list)

    for i in range(5):
        action.execute(map)
        
        assert player.move_total == player.move + move_list[i%3]
        assert player.attack_total == player.attack + attack_list[i%3]
        assert player.defense_total == player.defense + defense_list[i%3]


def test_random_roll_dice():
    map = sample_map()
    player = map.players[0]

    action = RollDiceAction(0)

    for _ in range(100):
        action.execute(map)

        assert player.move_total > player.move and player.move_total <= player.move + 6
        assert player.attack_total > player.attack and player.attack_total <= player.move + 6
        assert player.move_total > player.move and player.move_total <= player.move + 6
