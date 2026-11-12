"""
Integration tests: several classes working together.

Each test plays a chain of actions on a real Map / Board / managers
(no mock on the game logic), like a player would during a turn:
    roll the dice -> assign the dice -> move / attack -> monsters' turn,
    first by chaining the actions, then through the GameManager states.
"""

from ctypes import ArgumentError
from unittest.mock import Mock

import pytest
from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.actions.errors.MoveNotValid import MoveNotValid
from ocd_lib.actions.errors.NotEnoughAttack import NotEnoughAttack
from ocd_lib.actions.errors.NotInRange import NotInRange
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.PlayerManager import PlayerManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
from ocd_lib.models.entities.Monster import Monster
from ocd_lib.models.entities.playerType.Player_base import PlayerBase
from ocd_lib.state.StateAssignDice import StateAssignDice
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateGameOver import StateGameOver
from ocd_lib.state.StateMonster import StateMonster
from ocd_lib.state.StatePlayer import StatePlayer
from ocd_lib.state.StateRollDice import StateRollDice
from ocd_lib.state.StateWin import StateWin
from utils.ascii_map import ascii_map, make_grid, make_monster


def make_player(hp: int = 10, move: int = 1, attack: int = 1, defense: int = 1, range: int = 2) -> PlayerBase:
    """A fresh player: no dice yet (0,0,0), totals equal to the base stats."""
    return PlayerBase(hp, 10, move, attack, defense, range, 0, 0, move, attack, defense)


### dice -> assign ###

def test_player_has_no_dice_then_rolls_then_assigns():
    map = ascii_map(["P.."], [make_player(move=1, attack=1, defense=1)])
    player = map.players[0]
    assert player.dices == (0, 0, 0)

    DefinedRollDiceAction(0, [(2, 4, 5)]).execute(map)
    assert player.dices == (2, 4, 5)
    # rolling alone changes nothing on the totals
    assert (player.move_total, player.attack_total, player.defense_total) == (1, 1, 1)

    AssignDiceAction(0, 2, 0, 1).execute(map)  # move<-5, attack<-2, defense<-4
    assert player.move_total == 1 + 5
    assert player.attack_total == 1 + 2
    assert player.defense_total == 1 + 4


def test_random_roll_then_assign_stays_coherent():
    map = ascii_map(["P.."], [make_player(move=2, attack=3, defense=4)])
    player = map.players[0]

    RollDiceAction(0).execute(map)
    assert all(1 <= die <= 6 for die in player.dices)
    AssignDiceAction(0, 0, 1, 2).execute(map)

    assert player.move_total == 2 + player.dices[0]
    assert player.attack_total == 3 + player.dices[1]
    assert player.defense_total == 4 + player.dices[2]


def test_next_turn_assign_restarts_from_the_base_stats_not_the_old_totals():
    map = ascii_map(["P.."], [make_player(move=1, attack=1, defense=1)])
    player = map.players[0]
    roll = DefinedRollDiceAction(0, [(6, 6, 6), (1, 1, 1)])

    roll.execute(map)
    AssignDiceAction(0, 0, 1, 2).execute(map)
    assert player.attack_total == 7

    roll.execute(map)
    AssignDiceAction(0, 0, 1, 2).execute(map)
    assert player.attack_total == 2  # 1 base + 1, the 6 of the last turn is gone


def test_reward_stat_is_counted_by_the_next_dice_assignment():
    map = ascii_map(["P.."], [make_player(move=1, attack=1, defense=1)])
    player = map.players[0]

    RewardStatAction(0, attack=2, defense=1, move=3).execute(map)
    DefinedRollDiceAction(0, [(1, 2, 3)]).execute(map)
    AssignDiceAction(0, 0, 1, 2).execute(map)

    assert player.move_total == (1 + 3) + 1
    assert player.attack_total == (1 + 2) + 2
    assert player.defense_total == (1 + 1) + 3


### dice -> assign -> move ###

def test_cannot_move_far_before_dice_then_can_after_assigning_them():
    map = ascii_map(["P...."], [make_player(move=1)])
    player = map.players[0]

    # 3 tiles away costs 6 move points, the player only has 1
    with pytest.raises(MoveNotValid):
        MoveAction(0, 3, 0).execute(map)
    assert player.posx == 0

    DefinedRollDiceAction(0, [(5, 1, 1)]).execute(map)
    AssignDiceAction(0, 0, 1, 2).execute(map)  # move_total = 1 + 5 = 6
    MoveAction(0, 3, 0).execute(map)

    assert (player.posx, player.posy) == (3, 0)


def test_the_dice_assigned_to_move_decide_how_far_the_player_goes():
    map = ascii_map(["P...."], [make_player(move=1)])
    DefinedRollDiceAction(0, [(1, 6, 6)]).execute(map)

    AssignDiceAction(0, 0, 1, 2).execute(map)  # small die on move: total 2
    with pytest.raises(MoveNotValid):
        MoveAction(0, 2, 0).execute(map)  # costs 4

    AssignDiceAction(0, 1, 0, 2).execute(map)  # big die on move: total 7
    MoveAction(0, 2, 0).execute(map)

    assert map.players[0].posx == 2


### dice -> assign -> attack ###

def test_attack_chain_needs_the_dice_then_spends_attack_points():
    monster = make_monster(attack=1, hp=5, defense=3, range=1)
    map = ascii_map(["PM"], [make_player(attack=1, range=2)], monster)
    player = map.players[0]
    target = map.monsters[0]

    # 1 attack point < 3 defense of the monster
    with pytest.raises(NotEnoughAttack):
        AttackAction(0, 0).execute(map)

    DefinedRollDiceAction(0, [(1, 6, 1)]).execute(map)
    AssignDiceAction(0, 0, 1, 2).execute(map)  # attack_total = 1 + 6 = 7
    assert player.attack_total == 7

    AttackAction(0, 0).execute(map)
    AttackAction(0, 0).execute(map)
    assert target.hp == 5 - 2
    assert player.attack_total == 7 - 3 - 3

    # 1 point left: not enough for a third hit
    with pytest.raises(NotEnoughAttack):
        AttackAction(0, 0).execute(map)
    assert target.hp == 3


def test_attacks_are_blocked_again_after_the_next_assignment_gives_a_weak_die():
    monster = make_monster(attack=1, hp=5, defense=3, range=1)
    map = ascii_map(["PM"], [make_player(attack=1, range=2)], monster)
    roll = DefinedRollDiceAction(0, [(1, 6, 1), (1, 1, 1)])

    roll.execute(map)
    AssignDiceAction(0, 0, 1, 2).execute(map)
    AttackAction(0, 0).execute(map)

    roll.execute(map)
    AssignDiceAction(0, 0, 1, 2).execute(map)  # attack_total = 1 + 1 = 2 < 3
    with pytest.raises(NotEnoughAttack):
        AttackAction(0, 0).execute(map)


def test_move_then_attack_with_the_same_assigned_dice():
    monster = make_monster(attack=1, hp=2, defense=1, range=1)
    map = ascii_map(["P..M"], [make_player(move=1, attack=1, range=2)], monster)
    player = map.players[0]
    target = map.monsters[0]
    DefinedRollDiceAction(0, [(4, 3, 1)]).execute(map)
    AssignDiceAction(0, 0, 1, 2).execute(map)  # move 5, attack 4

    with pytest.raises(NotInRange):  # monster too far to be hit from the start
        AttackAction(0, 0).execute(map)

    MoveAction(0, 2, 0).execute(map)  # next to the monster
    AttackAction(0, 0).execute(map)
    AttackAction(0, 0).execute(map)

    assert player.posx == 2
    assert target.hp == 0
    assert player.attack_total == 4 - 1 - 1


### dice -> assign -> monsters' turn ###

@pytest.mark.parametrize("defense_die", [1, 3, 6])
def test_defense_dice_reduce_the_damage_of_the_monster_turn(defense_die: int):
    monster = make_monster(attack=12, hp=5, defense=1, range=2)
    map = ascii_map(["PM"], [make_player(hp=20, defense=1)], monster)
    player = map.players[0]
    DefinedRollDiceAction(0, [(1, 1, defense_die)]).execute(map)
    AssignDiceAction(0, 0, 1, 2).execute(map)  # defense_total = 1 + defense_die
    defense_total = 1 + defense_die

    damages = MonsterManager().attaque(map)
    assert damages == [12 // defense_total]

    PlayerManager().takeDamage(damages[0], player.defense_total, player)
    assert player.hp == 20 - (12 // defense_total) // defense_total


def test_a_killed_monster_does_not_hit_back_after_the_player_attacks():
    monster = make_monster(attack=8, hp=1, defense=1, range=2)
    map = ascii_map(["PM"], [make_player(hp=10, attack=1, defense=1)], monster)
    DefinedRollDiceAction(0, [(1, 1, 1)]).execute(map)
    AssignDiceAction(0, 0, 1, 2).execute(map)

    AttackAction(0, 0).execute(map)

    assert map.monsters[0].hp == 0
    assert MonsterManager().attaque(map) == [0]


def test_reward_hp_heals_a_player_hurt_by_the_monster_turn():
    monster = make_monster(attack=8, hp=5, defense=1, range=2)
    map = ascii_map(["PM"], [make_player(hp=10, defense=1)], monster)
    player = map.players[0]
    DefinedRollDiceAction(0, [(1, 1, 1)]).execute(map)
    AssignDiceAction(0, 0, 1, 2).execute(map)

    damages = MonsterManager().attaque(map)
    PlayerManager().takeDamage(damages[0], player.defense_total, player)
    assert player.hp < 10

    RewardHpAction(0).execute(map)

    assert player.hp == player.max_hp


### the whole turn through the GameManager (state machine) ###

def make_game(rows: list[str], monster: Monster, player: AbcPlayer, levels: int = 1) -> GameManager:
    board = Board(grids=[make_grid(rows, monster) for _ in range(levels)], players=[player])
    board.createMap(0)
    return GameManager(
        board=board,
        loader_new_game=Mock(),
        loader_maps=Mock(),
        saver=Mock(),
        player_manager=PlayerManager(),
        monster_manager=MonsterManager(),
        grid_loader=Mock(),
    )


def current_map(game: GameManager) -> Map:
    """The map played by the game (it always exists in these tests)."""
    assert game.board.current_map is not None
    return game.board.current_map


def play_dice_phases(game: GameManager, dice: tuple[int, int, int], assign: tuple[int, int, int] = (0, 1, 2)) -> None:
    """RollDice state -> AssignDice state -> arrive in the Player state."""
    game.execute(DefinedRollDiceAction(0, [dice]))
    game.next()
    game.execute(AssignDiceAction(0, *assign))
    game.next()


def test_a_turn_goes_through_every_state_in_order():
    monster = make_monster(attack=1, hp=5, defense=1, range=1)
    player = make_player(hp=10, move=1, attack=1, range=2)
    game = make_game(["P..M"], monster, player)
    assert isinstance(game.state, StateRollDice)

    game.execute(DefinedRollDiceAction(0, [(5, 3, 1)]))
    assert player.dices == (5, 3, 1)
    game.next()
    assert isinstance(game.state, StateAssignDice)

    game.execute(AssignDiceAction(0, 0, 1, 2))  # move 6, attack 4
    game.next()
    assert isinstance(game.state, StatePlayer)

    game.execute(MoveAction(0, 2, 0))
    game.next()
    assert isinstance(game.state, StateMonster)
    assert (player.posx, player.posy) == (2, 0)

    game.next()
    assert isinstance(game.state, StateRollDice)


def test_the_dice_are_reset_when_the_new_turn_starts():
    monster = make_monster(attack=1, hp=5, defense=1, range=1)
    player = make_player()
    game = make_game(["P..M"], monster, player)
    play_dice_phases(game, (4, 4, 4))
    assert player.dices == (4, 4, 4)

    game.next()  # player -> monsters
    game.next()  # monsters -> new roll

    assert player.dices == (0, 0, 0)
    game.execute(DefinedRollDiceAction(0, [(1, 2, 3)]))  # can roll again
    assert player.dices == (1, 2, 3)


def test_the_state_refuses_actions_of_another_phase():
    monster = make_monster(attack=1, hp=5, defense=1, range=1)
    player = make_player(range=2)
    game = make_game(["PM"], monster, player)

    # RollDice state: no assignment, no attack, no move
    for action in (AssignDiceAction(0, 0, 1, 2), AttackAction(0, 0), MoveAction(0, 0, 0)):
        with pytest.raises(ArgumentError):
            game.execute(action)

    game.execute(DefinedRollDiceAction(0, [(1, 1, 1)]))
    with pytest.raises(ArgumentError):  # a player rolls only once
        game.execute(DefinedRollDiceAction(0, [(6, 6, 6)]))
    assert player.dices == (1, 1, 1)

    game.next()
    with pytest.raises(ArgumentError):  # can't roll again nor attack before the assignment
        game.execute(RollDiceAction(0))
    with pytest.raises(ArgumentError):
        game.execute(AttackAction(0, 0))


def test_attack_through_the_manager_needs_the_assigned_dice():
    monster = make_monster(attack=1, hp=5, defense=3, range=1)
    player = make_player(attack=1, range=2)
    game = make_game(["PM"], monster, player)
    play_dice_phases(game, (1, 6, 1))  # attack_total = 7

    game.execute(AttackAction(0, 0))
    game.execute(AttackAction(0, 0))
    with pytest.raises(NotEnoughAttack):
        game.execute(AttackAction(0, 0))

    assert current_map(game).monsters[0].hp == 3
    assert player.attack_total == 1


def test_a_failed_action_does_not_break_the_state():
    monster = make_monster(attack=1, hp=5, defense=1, range=1)
    player = make_player(move=1)
    game = make_game(["P...M"], monster, player)
    play_dice_phases(game, (1, 1, 1))  # move_total = 2

    with pytest.raises(MoveNotValid):
        game.execute(MoveAction(0, 3, 0))
    game.execute(MoveAction(0, 1, 0))  # the player can still play

    assert isinstance(game.state, StatePlayer)
    assert player.posx == 1


def test_monsters_turn_uses_the_defense_assigned_this_turn():
    monster = make_monster(attack=12, hp=5, defense=1, range=2)
    player = make_player(hp=20, defense=1)
    game = make_game(["PM"], monster, player)
    play_dice_phases(game, (1, 1, 5), assign=(0, 1, 2))  # defense_total = 6

    game.next()  # entering StateMonster applies the damage

    assert isinstance(game.state, StateMonster)
    assert player.hp == 20 - (12 // 6) // 6


def test_an_out_of_range_monster_does_not_hurt_the_player():
    monster = make_monster(attack=12, hp=5, defense=1, range=1)
    player = make_player(hp=20)
    game = make_game(["P..M"], monster, player)
    play_dice_phases(game, (1, 1, 1))

    game.next()

    assert player.hp == 20


def test_a_player_killed_by_the_monsters_is_removed_from_the_board():
    monster = make_monster(attack=100, hp=5, defense=1, range=2)
    player = make_player(hp=1)
    game = make_game(["PM"], monster, player)
    play_dice_phases(game, (1, 1, 1))

    game.next()

    assert game.board.players == []
    assert current_map(game).players == []


def test_killing_the_last_monster_ends_the_level():
    monster = make_monster(attack=1, hp=1, defense=1, range=1)
    player = make_player(attack=1, range=2)
    game = make_game(["PM"], monster, player, levels=2)
    play_dice_phases(game, (1, 1, 1))

    game.execute(AttackAction(0, 0))
    game.next()

    assert isinstance(game.state, StateEndLvl)


def test_the_game_is_over_when_the_monsters_kill_the_last_player():
    monster = make_monster(attack=100, hp=5, defense=1, range=2)
    player = make_player(hp=1)
    game = make_game(["PM"], monster, player)
    play_dice_phases(game, (1, 1, 1))
    game.next()  # monsters kill the player

    game.next()

    assert isinstance(game.state, StateGameOver)


def test_game_over_is_detected_by_the_player_state_when_every_player_is_dead():
    monster = make_monster(attack=1, hp=5, defense=1, range=1)
    player = make_player(hp=10)
    game = make_game(["P..M"], monster, player)
    play_dice_phases(game, (1, 1, 1))
    player.hp = 0

    game.next()

    assert isinstance(game.state, StateGameOver)
    with pytest.raises(ValueError):
        game.next()  # nothing after the game over


def test_dead_monsters_are_removed_only_when_the_player_state_ends():
    monster = make_monster(attack=1, hp=1, defense=1, range=1)
    player = make_player(attack=1, range=2)
    game = make_game(["PM"], monster, player)  # one level: next state is the win
    play_dice_phases(game, (1, 1, 1))

    game.execute(AttackAction(0, 0))
    # still in the list right after the attack (a future "undo" will need it)
    assert [m.hp for m in current_map(game).monsters] == [0]

    game.next()

    assert current_map(game).monsters == []
    assert isinstance(game.state, StateWin)
