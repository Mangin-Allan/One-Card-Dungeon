"""
Full game scenarios: ONE game that lives through several turns / levels.

Nothing is rebuilt between the steps: the same board, the same player,
the same managers. We check that what happens in one turn is still there
in the next one (position, dice, totals, hp, stats).
"""

from ctypes import ArgumentError

import pytest
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.errors.NotEnoughAttack import NotEnoughAttack
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StateRollDice import StateRollDice
from ocd_lib.state.StateWin import StateWin
from utils.ascii_map import make_monster
from utils.game_helpers import map_of, new_game, new_player, roll_and_assign


def test_two_levels_won_over_several_turns():
    # level 1 and 2: the player starts on the left, the monster stands on the right
    monster = make_monster(attack=4, hp=2, defense=1, range=2, move=1)
    player = new_player(hp=10, move=1, attack=1, defense=1, range=2)
    game = new_game([["P..M"], ["P..M"]], monster, player)

    # ---- level 1, turn 1: walk next to the monster and hit it once ----
    roll_and_assign(game, (5, 3, 1))  # move 6, attack 4, defense 2
    assert (player.move_total, player.attack_total, player.defense_total) == (6, 4, 2)

    game.execute(MoveAction(0, 2, 0))
    game.execute(AttackAction(0, 0))
    assert map_of(game).monsters[0].hp == 1
    assert player.attack_total == 3

    game.next()  # the monster is alive: it hits back
    assert isinstance(game.state, StateMonster)
    assert player.hp == 10 - 4 // 2  # defense_total is 2 -> lose 2 hp

    # ---- level 1, turn 2: what happened in turn 1 is still there ----
    game.next()
    assert isinstance(game.state, StateRollDice)
    assert (player.posx, player.posy) == (2, 0)  # the move is kept
    assert player.dices == (0, 0, 0)  # but the dice are reset for the new turn
    assert map_of(game).monsters[0].hp == 1  # the monster is still hurt

    roll_and_assign(game, (2, 6, 3))
    game.execute(AttackAction(0, 0))  # already next to it: no need to move
    assert map_of(game).monsters[0].hp == 0

    # ---- the level is cleared: the dead monster is removed, the reward phase starts ----
    game.next()
    assert isinstance(game.state, StateEndLvl)
    assert game.board.current_map_index == 1
    assert (player.posx, player.posy) == (
        0,
        0,
    )  # the new map puts the player back on its spawn
    assert player.hp == 8  # the hp lost on level 1 are kept

    game.execute(RewardHpAction(0))
    assert player.hp == 10
    with pytest.raises(ArgumentError):  # one reward per player
        game.execute(RewardStatAction(0, attack=1))

    # ---- level 2: the reward is followed by a new roll ----
    game.next()
    assert isinstance(game.state, StateRollDice)
    assert player.dices == (0, 0, 0)

    roll_and_assign(game, (2, 1, 1))  # move 3
    game.execute(MoveAction(0, 1, 0))
    game.next()
    assert isinstance(game.state, StateMonster)
    assert player.hp == 10  # the monster is too far to hit
    game.next()

    roll_and_assign(game, (4, 5, 1))  # move 5, attack 6
    game.execute(MoveAction(0, 2, 0))
    game.execute(AttackAction(0, 0))
    game.execute(AttackAction(0, 0))
    assert map_of(game).monsters[0].hp == 0

    game.next()
    assert isinstance(game.state, StateWin)
    with pytest.raises(ArgumentError):
        game.execute(AttackAction(0, 0))
    with pytest.raises(ValueError):
        game.next()


def test_the_player_slowly_dies_and_the_dice_decide_how_fast():
    # the monster has 3 defense: with weak dice the player can never hit it
    monster = make_monster(attack=4, hp=5, defense=3, range=2)
    player = new_player(hp=5, attack=1, defense=1)
    game = new_game([["PM"]], monster, player)

    # turn 1: weak dice, the attack fails, defense_total is 2 -> lose 2 hp
    roll_and_assign(game, (1, 1, 1))
    with pytest.raises(NotEnoughAttack):
        game.execute(AttackAction(0, 0))
    game.next()
    assert player.hp == 3
    game.next()

    # turn 2: the player puts the 6 on defense (defense_total 7) -> no damage at all
    roll_and_assign(game, (1, 2, 6), assign=(0, 1, 2))
    game.next()
    assert player.hp == 3
    game.next()

    # turn 3: weak dice again
    roll_and_assign(game, (1, 1, 1))
    game.next()
    assert player.hp == 1
    game.next()

    # turn 4: the last hit
    roll_and_assign(game, (1, 1, 1))
    game.next()
    assert isinstance(game.state, StateMonster)
    assert player.hp <= 0
    # the dead player stays on the map: the index of each player never changes
    assert game.board.players == [player]
    assert map_of(game).players == [player]

    game.next()
    assert isinstance(game.state, StateGameOver)
    with pytest.raises(ValueError):
        game.next()


def test_three_levels_with_several_rolls_per_level_and_rewards_in_between():
    # every monster has 2 hp, so we hit it once per turn: 2 turns (2 rolls) per level here
    monster = make_monster(attack=2, hp=2, defense=1, range=2)
    player = new_player(hp=10, attack=1, defense=1, range=2)
    game = new_game([["PM"], ["PM"], ["PM"]], monster, player)

    # ---- level 1, turn 1 ----
    roll_and_assign(game, (1, 6, 1))  # attack_total 7, defense_total 2
    game.execute(AttackAction(0, 0))
    assert (map_of(game).monsters[0].hp, player.attack_total) == (1, 6)
    game.next()  # monsters: 2 // 2 -> 1 damage
    assert player.hp == 9
    game.next()

    # ---- level 1, turn 2: a new roll, the totals start again from the base stats ----
    assert isinstance(game.state, StateRollDice)
    roll_and_assign(game, (1, 3, 1))  # attack_total 1 + 3, not 6 + 3
    assert player.attack_total == 4
    game.execute(AttackAction(0, 0))
    game.next()
    assert isinstance(game.state, StateEndLvl)  # the monster is dead
    game.execute(RewardStatAction(0, attack=2))
    assert player.attack == 3  # the reward changes the base stat only
    assert player.attack_total == 1  # the totals were reset to the base stats at the end of the level

    # ---- level 2, turn 1 ----
    game.next()
    assert isinstance(game.state, StateRollDice)
    assert game.board.current_map_index == 1
    assert map_of(game).monsters[0].hp == 2  # a fresh monster
    roll_and_assign(game, (1, 1, 1))  # the reward is in the totals: 3 + 1
    assert player.attack_total == 4
    game.execute(AttackAction(0, 0))
    game.next()
    assert player.hp == 8
    game.next()

    # ---- level 2, turn 2 ----
    roll_and_assign(game, (1, 1, 1))
    game.execute(AttackAction(0, 0))
    game.next()
    assert isinstance(game.state, StateEndLvl)
    game.execute(RewardHpAction(0))
    assert player.hp == player.max_hp

    # ---- level 3: last one ----
    game.next()
    assert game.board.current_map_index == 2
    roll_and_assign(game, (1, 2, 1))
    assert player.attack_total == 5
    game.execute(AttackAction(0, 0))
    game.next()
    assert player.hp == 9
    game.next()

    roll_and_assign(game, (1, 1, 1))
    game.execute(AttackAction(0, 0))
    game.next()
    assert isinstance(game.state, StateWin)
    assert player.hp == 9


def test_many_turns_without_any_attack_the_player_only_walks():
    # the monster is far away: the player walks one tile per turn, and rolls every turn
    monster = make_monster(attack=4, hp=1, defense=1, range=2, move=1)
    player = new_player(hp=10, move=1, attack=1, defense=1, range=2)
    game = new_game([["P.....M"]], monster, player)

    for turn in range(1, 6):
        assert isinstance(game.state, StateRollDice)
        assert player.dices == (0, 0, 0)  # the dice of the last turn are gone
        roll_and_assign(game, (1, 1, 1))  # move_total 2 = exactly one tile
        game.execute(MoveAction(0, turn, 0))
        game.next()  # end of the turn: the monsters play
        assert isinstance(game.state, StateMonster)
        # too far to hit until the 5th move puts the player next to it (4 // 2 = 2 damage)
        assert player.hp == (10 if turn < 5 else 8)
        game.next()

    assert (player.posx, player.posy) == (5, 0)  # every move was kept

    # 6th turn: now next to the monster, one hit is enough
    roll_and_assign(game, (1, 1, 1))
    game.execute(AttackAction(0, 0))
    game.next()
    assert isinstance(game.state, StateWin)
    assert player.hp == 8
