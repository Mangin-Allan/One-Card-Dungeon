import pytest
from utils.create_map import sample_board

from ocd_lib.actions.interfaces.IPlayerAction import IPlayerAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Map import Map
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateWin import StateWin


class MockPlayerAction(IPlayerAction):
    def execute(self, map: Map) -> None:
        return

class MockIAction(IAction):
    def execute(self, map: Map) -> None:
        return
    

def test_validates_only_player_actions():
    board = sample_board()
    state = StatePlayer(board)

    assert state.isValidAction(MockPlayerAction())
    assert not state.isValidAction(MockIAction())


def test_next_state_alive_with_monster():
    board = sample_board()
    board.createMap(0)

    assert StatePlayer(board).next(board) is StateMonster


def test_next_state_dead_player():
    board = sample_board()
    board.createMap(0)

    for player in board.players:
        player.hp = 0
    
    assert StatePlayer(board).next(board) is StateGameOver

def test_next_state_empty_map():
    board = sample_board()
    board.createMap(0)

    board.current_map.monsters.clear() # type: ignore -> Valide car create_map est bien appelé.

    assert StatePlayer(board).next(board) is StateEndLvl

def test_next_state_empty_last_map():
    board = sample_board()
    board.createMap(len(board.grids) - 1)

    board.current_map.monsters.clear() # type: ignore -> Valide car create_map est bien appelé.

    assert StatePlayer(board).next(board) is StateWin


def test_next_requires_a_current_map():
    board = sample_board()

    with pytest.raises(ValueError, match="current map is empty"):
        StatePlayer(board).next(board)


def test_next_removes_the_dead_monsters():
    board = sample_board()
    board.createMap(0)
    board.current_map.monsters[0].hp = 0 # type: ignore -> Valide car create_map est bien appelé.
    state = StatePlayer(board)

    # still there until the state changes (a future undo will need it)
    assert len(board.current_map.monsters) == 1 # type: ignore -> Valide car create_map est bien appelé.

    assert state.next(board) is StateEndLvl
    assert board.current_map.monsters == [] # type: ignore -> Valide car create_map est bien appelé.


def test_next_removes_the_dead_monsters_of_the_last_map():
    board = sample_board()
    board.createMap(len(board.grids) - 1)
    board.current_map.monsters[0].hp = -2 # type: ignore -> Valide car create_map est bien appelé.

    assert StatePlayer(board).next(board) is StateWin


def test_next_keeps_the_alive_monsters():
    board = sample_board()
    board.createMap(0)

    assert StatePlayer(board).next(board) is StateMonster
    assert len(board.current_map.monsters) == 1 # type: ignore -> Valide car create_map est bien appelé.
