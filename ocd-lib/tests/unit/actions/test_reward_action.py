from unittest.mock import MagicMock

import pytest
from actions.RewardHpAction import RewardHpAction
from actions.RewardStatAction import RewardStatAction
from interfaces.IAction import IAction
from interfaces.IAction import IAction
from models.board.Board import Board
from models.board.Grid import Grid
from models.board.Tile import Tile
from models.entities.AbcEntity import AbcEntity
from models.entities.AbcPlayer import AbcPlayer
from models.entities.playerType.Player_base import PlayerBase


def sample_tiles():
    """Fixture fournissant une grille 2x2 de cartes Tile."""
    return [
        [Tile(walkable=True, spawn_monster=False, spawn_player=True), Tile(walkable=False, spawn_monster=False, spawn_player=False)],
        [Tile(walkable=True, spawn_monster=True, spawn_player=False), Tile(walkable=True, spawn_monster=False, spawn_player=False)]
    ]


def mock_monster() -> AbcEntity:
    """Fixture fournissant un mock d'Entity pour le monstre."""
    return MagicMock(spec=AbcEntity)


def player() -> AbcPlayer:
    """Fixture fournissant un mock d'Entity pour le player."""
    return PlayerBase(6,6,1,1,1,1,1,1,1,1,1)


def sample_board() -> Board:
    """Fixture fournissant une grille 2x2 de cartes Tile."""
    return Board(
        grids = [
            Grid(sample_tiles(),mock_monster())
        ],
        players=[player(),player()]
    )


@pytest.mark.parametrize(
    ("player","range","attack","defense","move"),
    [
        (0,1,0,0,0),
        (0,0,1,0,0),
        (0,0,0,1,0),
        (0,0,0,0,1),
        (0,2,0,0,0),
        (1,1,0,0,0),
    ]
)
def test_add_stat(player: int,range: int,attack: int,defense: int,move: int):
    board: Board = sample_board()
    current_player: AbcPlayer = board.players[player].model_copy()
    action: IAction = RewardStatAction(
        player=player,
        range=range,
        attack=attack,
        defense=defense,
        move=move
    )

    action.execute(board)

    assert board.players[player].attack == current_player.attack + attack
    assert board.players[player].defense == current_player.defense + defense
    assert board.players[player].range == current_player.range + range
    assert board.players[player].move == current_player.move + move


@pytest.mark.parametrize(
    ("player","base_hp"),
    [
        (0,6),
        (0,3),
        (1,6),
        (1,3)
    ]
)
def test_add_hp(player: int, base_hp: int):
    board: Board = sample_board()
    board.players[player].hp = base_hp
    current_player: AbcPlayer = board.players[player].model_copy()
    action: IAction = RewardHpAction(
        player=player
    )

    action.execute(board)

    assert board.players[player].hp == current_player.max_hp