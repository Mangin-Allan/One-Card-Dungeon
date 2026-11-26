from unittest.mock import Mock, call

from ocd_lib.actions.interfaces.IMonsterAction import IMonsterAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.models.board.Map import Map
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StateRollDice import StateRollDice
from pytest import MonkeyPatch
from utils.create_map import sample_board


class MockMonsterAction(IMonsterAction):
    def execute(self, map: Map):
        return


class MockIAction(IAction):
    def execute(self, map: Map) -> None:
        return


def mock_attaque(game_map: Map) -> list[int]:
    return [2, 0]


def test_execute_applies_damage_and_keeps_dead_players_on_the_map(monkeypatch: MonkeyPatch):
    """A dead player stays in the lists: the index of each player never changes (multiplayer)."""
    board = sample_board()
    board.createMap(0)
    current_map = board.current_map
    assert current_map is not None
    dead_player, alive_player = current_map.players
    dead_player.hp = 0
    take_damage = Mock()

    monkeypatch.setattr(
        StateMonster.monster_manager,
        "attaque",
        mock_attaque,
    )
    monkeypatch.setattr(StateMonster.player_manager, "takeDamage", take_damage)

    StateMonster(board)

    take_damage.assert_has_calls([call(2, 1, dead_player), call(0, 1, alive_player)])
    assert take_damage.call_count == 2
    assert board.players == [dead_player, alive_player]
    assert current_map.players == [dead_player, alive_player]


def test_execute_keeps_a_player_alive_after_taking_damage(
    monkeypatch: MonkeyPatch,
):
    board = sample_board()
    board.createMap(0)
    current_map = board.current_map
    assert current_map is not None
    player = current_map.players[0]
    player.hp = 5
    take_damage = Mock()

    monkeypatch.setattr(
        StateMonster.monster_manager,
        "attaque",
        mock_attaque,
    )
    monkeypatch.setattr(StateMonster.player_manager, "takeDamage", take_damage)

    StateMonster(board)

    take_damage.assert_has_calls(
        [call(2, 1, player), call(0, 1, current_map.players[1])]
    )
    assert take_damage.call_count == 2
    assert player.hp == 5
    assert player in board.players
    assert player in current_map.players


def test_validates_only_monster_actions():
    board = sample_board()
    board.createMap(0)
    state = StateMonster(board)

    assert state.isValidAction(MockMonsterAction())
    assert not state.isValidAction(MockIAction())


def test_next_state_is_dice():
    board = sample_board()
    board.createMap(0)

    assert StateMonster(board).next(board) is StateRollDice


def test_next_state_is_game_over_when_no_player_is_alive():
    board = sample_board()
    board.createMap(0)
    for player in board.players:
        player.hp = 0

    assert StateMonster(board).next(board) is StateGameOver



def mock_summed_attaque(game_map: Map) -> list[int]:
    return [8, 0]  # two monsters with 4 attack on the first player


def test_execute_applies_the_defense_once_on_the_summed_attacks(monkeypatch: MonkeyPatch):
    # (4 + 4) // 5 = 1 damage, even if each monster alone would do 4 // 5 = 0
    board = sample_board()
    board.createMap(0)
    current_map = board.current_map
    assert current_map is not None
    first_player = current_map.players[0]
    first_player.hp = 10
    first_player.defense_total = 5

    monkeypatch.setattr(StateMonster.monster_manager, "attaque", mock_summed_attaque)

    StateMonster(board)

    assert first_player.hp == 9


def test_two_monsters_killing_a_player_at_1_hp_do_not_crash(monkeypatch: MonkeyPatch):
    """Two attacks on a player at 1 hp: it dies once, stays on the map, nothing is removed twice."""
    board = sample_board()
    board.createMap(0)
    current_map = board.current_map
    assert current_map is not None
    first_player = current_map.players[0]
    first_player.hp = 1
    first_player.defense_total = 1

    monkeypatch.setattr(StateMonster.monster_manager, "attaque", mock_summed_attaque)

    StateMonster(board)

    assert first_player.hp <= 0
    assert first_player in board.players
    assert first_player in current_map.players
    assert StateMonster.next(StateMonster.__new__(StateMonster), board) is not StateGameOver
