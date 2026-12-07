from ctypes import ArgumentError

import pytest
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.managers.CoopTurn import CoopTurn
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from utils.ascii_map import make_monster
from utils.game_helpers import map_of, new_game, new_player

LEVEL = [
    "P....",
    "P....",
    "....M",
]


def duo() -> CoopTurn:
    return CoopTurn(new_game([LEVEL, LEVEL], make_monster(), new_player(), new_player()))


def roll_and_assign_both(turn: CoopTurn) -> None:
    for player in (0, 1):
        turn.execute(DefinedRollDiceAction(player, [(2, 1, 1)]))
    for player in (0, 1):
        turn.execute(AssignDiceAction(player, 0, 1, 2))


def test_the_dice_are_assigned_once_both_players_rolled():
    turn = duo()

    turn.execute(DefinedRollDiceAction(0, [(1, 2, 3)]))
    assert isinstance(turn.game.state, StateRollDice)
    turn.execute(DefinedRollDiceAction(1, [(1, 2, 3)]))

    assert isinstance(turn.game.state, StateAssignDice)


def test_a_second_roll_of_the_same_player_is_ignored():
    turn = duo()
    turn.execute(DefinedRollDiceAction(0, [(1, 2, 3)]))

    turn.execute(DefinedRollDiceAction(0, [(6, 6, 6)]))

    assert turn.game.board.players[0].dices == (1, 2, 3)


def test_the_first_player_plays_once_both_assigned_their_dice():
    turn = duo()

    roll_and_assign_both(turn)

    assert isinstance(turn.game.state, StatePlayer)
    assert turn.active_player == 0


def test_the_second_player_cannot_move_during_the_turn_of_the_first():
    turn = duo()
    roll_and_assign_both(turn)

    with pytest.raises(ArgumentError):
        turn.execute(MoveAction(1, 1, 1))


def test_the_monsters_play_after_the_second_player():
    turn = duo()
    roll_and_assign_both(turn)

    turn.end_turn(0)
    assert turn.active_player == 1 and isinstance(turn.game.state, StatePlayer)
    turn.end_turn(1)

    assert isinstance(turn.game.state, StateMonster)
    assert turn.rolled == [] and turn.assigned == []


def test_a_dead_player_neither_rolls_nor_plays():
    turn = duo()
    turn.game.board.players[1].hp = 0

    turn.execute(DefinedRollDiceAction(0, [(2, 1, 1)]))
    turn.execute(AssignDiceAction(0, 0, 1, 2))
    turn.end_turn(0)

    assert isinstance(turn.game.state, StateMonster)
    assert not turn.waits_for(1)


def test_the_next_level_starts_once_both_players_are_rewarded():
    turn = duo()
    roll_and_assign_both(turn)
    map_of(turn.game).monsters[0].hp = 0
    turn.end_turn(0)
    assert isinstance(turn.game.state, StateEndLvl)

    turn.execute(RewardHpAction(0))
    assert isinstance(turn.game.state, StateEndLvl) and turn.waits_for(1)
    turn.execute(RewardHpAction(1))

    assert isinstance(turn.game.state, StateRollDice)
    assert turn.game.board.current_map_index == 1


def test_the_game_is_lost_when_the_monsters_kill_both_players():
    turn = duo()
    roll_and_assign_both(turn)
    for player in turn.game.board.players:
        player.hp = 0

    turn.end_turn(0)

    assert isinstance(turn.game.state, StateGameOver)
