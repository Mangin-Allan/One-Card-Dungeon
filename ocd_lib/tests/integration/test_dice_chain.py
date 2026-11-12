"""
Integration tests: several classes working together.

Each test plays a chain of actions on a real Map / Board / managers
(no mock on the game logic), like a player would during a turn:
    roll the dice -> assign the dice -> move / attack -> monsters' turn.
"""

import pytest
from ocd_lib.actions.AssigneDice import AssigneDice
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.actions.errors.MoveNotValid import MoveNotValid
from ocd_lib.actions.errors.NotEnoughAttack import NotEnoughAttack
from ocd_lib.actions.errors.NotInRange import NotInRange
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.actions.RewardStatAction import RewardStatAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.interfaces.IAction import IAction
from ocd_lib.interfaces.IActionError import IActionError
from ocd_lib.interfaces.IGamer import IGamer
from ocd_lib.loaders.BoardLoader import BoardLoader
from ocd_lib.loaders.GridLoader import GridLoader
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.PlayerManager import PlayerManager
from ocd_lib.models.board.Board import Board
from ocd_lib.models.board.Map import Map
from ocd_lib.models.entities.playerType.Player_base import PlayerBase
from ocd_lib.savers.BoardSaver import BoardSaver
from pytest_mock import MockerFixture
from utils.ascii_map import ascii_map, make_grid, make_monster


def make_player(hp: int = 10, move: int = 1, attack: int = 1, defense: int = 1, range: int = 2) -> PlayerBase:
    """A fresh player: no dice yet (0,0,0), totals equal to the base stats."""
    return PlayerBase(hp, 10, move, attack, defense, range, 0, 0, move, attack, defense)


class Replay(IAction):
    """Play a list of actions one after the other (a whole turn in one action)."""

    def __init__(self, *actions: IAction):
        self.actions = actions

    def execute(self, map: Map) -> None:
        for action in self.actions:
            action.execute(map)


### dice -> assign ###

def test_player_has_no_dice_then_rolls_then_assigns():
    map = ascii_map(["P.."], [make_player(move=1, attack=1, defense=1)])
    player = map.players[0]
    assert player.dices == (0, 0, 0)

    DefinedRollDiceAction(0, [(2, 4, 5)]).execute(map)
    assert player.dices == (2, 4, 5)
    # rolling alone changes nothing on the totals
    assert (player.move_total, player.attack_total, player.defense_total) == (1, 1, 1)

    AssigneDice(0, 2, 0, 1).execute(map)  # move<-5, attack<-2, defense<-4
    assert player.move_total == 1 + 5
    assert player.attack_total == 1 + 2
    assert player.defense_total == 1 + 4


def test_random_roll_then_assign_stays_coherent():
    map = ascii_map(["P.."], [make_player(move=2, attack=3, defense=4)])
    player = map.players[0]

    RollDiceAction(0).execute(map)
    assert all(1 <= die <= 6 for die in player.dices)
    AssigneDice(0, 0, 1, 2).execute(map)

    assert player.move_total == 2 + player.dices[0]
    assert player.attack_total == 3 + player.dices[1]
    assert player.defense_total == 4 + player.dices[2]


def test_next_turn_assign_restarts_from_the_base_stats_not_the_old_totals():
    map = ascii_map(["P.."], [make_player(move=1, attack=1, defense=1)])
    player = map.players[0]
    roll = DefinedRollDiceAction(0, [(6, 6, 6), (1, 1, 1)])

    roll.execute(map)
    AssigneDice(0, 0, 1, 2).execute(map)
    assert player.attack_total == 7

    roll.execute(map)
    AssigneDice(0, 0, 1, 2).execute(map)
    assert player.attack_total == 2  # 1 base + 1, the 6 of the last turn is gone


def test_reward_stat_is_counted_by_the_next_dice_assignation():
    map = ascii_map(["P.."], [make_player(move=1, attack=1, defense=1)])
    player = map.players[0]

    RewardStatAction(0, attack=2, defense=1, move=3).execute(map)
    DefinedRollDiceAction(0, [(1, 2, 3)]).execute(map)
    AssigneDice(0, 0, 1, 2).execute(map)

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
    AssigneDice(0, 0, 1, 2).execute(map)  # move_total = 1 + 5 = 6
    MoveAction(0, 3, 0).execute(map)

    assert (player.posx, player.posy) == (3, 0)


def test_the_dice_assigned_to_move_decide_how_far_the_player_goes():
    map = ascii_map(["P...."], [make_player(move=1)])
    DefinedRollDiceAction(0, [(1, 6, 6)]).execute(map)

    AssigneDice(0, 0, 1, 2).execute(map)  # small die on move: total 2
    with pytest.raises(MoveNotValid):
        MoveAction(0, 2, 0).execute(map)  # costs 4

    AssigneDice(0, 1, 0, 2).execute(map)  # big die on move: total 7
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
    AssigneDice(0, 0, 1, 2).execute(map)  # attack_total = 1 + 6 = 7
    assert player.attack_total == 7

    AttackAction(0, 0).execute(map)
    AttackAction(0, 0).execute(map)
    assert target.hp == 5 - 2
    assert player.attack_total == 7 - 3 - 3

    # 1 point left: not enough for a third hit
    with pytest.raises(NotEnoughAttack):
        AttackAction(0, 0).execute(map)
    assert target.hp == 3


def test_attacks_are_blocked_again_after_the_next_assignation_gives_a_weak_die():
    monster = make_monster(attack=1, hp=5, defense=3, range=1)
    map = ascii_map(["PM"], [make_player(attack=1, range=2)], monster)
    roll = DefinedRollDiceAction(0, [(1, 6, 1), (1, 1, 1)])

    roll.execute(map)
    AssigneDice(0, 0, 1, 2).execute(map)
    AttackAction(0, 0).execute(map)

    roll.execute(map)
    AssigneDice(0, 0, 1, 2).execute(map)  # attack_total = 1 + 1 = 2 < 3
    with pytest.raises(NotEnoughAttack):
        AttackAction(0, 0).execute(map)


def test_move_then_attack_with_the_same_assigned_dice():
    monster = make_monster(attack=1, hp=2, defense=1, range=1)
    map = ascii_map(["P..M"], [make_player(move=1, attack=1, range=2)], monster)
    player = map.players[0]
    target = map.monsters[0]
    DefinedRollDiceAction(0, [(4, 3, 1)]).execute(map)
    AssigneDice(0, 0, 1, 2).execute(map)  # move 5, attack 4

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
    AssigneDice(0, 0, 1, 2).execute(map)  # defense_total = 1 + defense_die
    defense_total = 1 + defense_die

    damages = MonsterManager().attaque(map)
    assert damages == [12 // defense_total]

    PlayerManager().takeDamage(damages[0], player.defense_total, player)
    assert player.hp == 20 - (12 // defense_total) // defense_total


def test_a_killed_monster_does_not_hit_back_after_the_player_attacks():
    monster = make_monster(attack=8, hp=1, defense=1, range=2)
    map = ascii_map(["PM"], [make_player(hp=10, attack=1, defense=1)], monster)
    DefinedRollDiceAction(0, [(1, 1, 1)]).execute(map)
    AssigneDice(0, 0, 1, 2).execute(map)

    AttackAction(0, 0).execute(map)

    assert map.monsters[0].hp == 0
    assert MonsterManager().attaque(map) == [0]


def test_reward_hp_heals_a_player_hurt_by_the_monster_turn():
    monster = make_monster(attack=8, hp=5, defense=1, range=2)
    map = ascii_map(["PM"], [make_player(hp=10, defense=1)], monster)
    player = map.players[0]
    DefinedRollDiceAction(0, [(1, 1, 1)]).execute(map)
    AssigneDice(0, 0, 1, 2).execute(map)

    damages = MonsterManager().attaque(map)
    PlayerManager().takeDamage(damages[0], player.defense_total, player)
    assert player.hp < 10

    RewardHpAction(0).execute(map)

    assert player.hp == player.max_hp


### the whole game with a gamer ###

class ScriptedGamer(IGamer):
    """A gamer that plays the same turn each time: roll, assign, then `turn`."""

    def __init__(self, dice: list[tuple[int, int, int]], assign: AssigneDice, turn: list[IAction]):
        self.roll = DefinedRollDiceAction(0, dice)
        self.assign = assign
        self.turn = turn
        self.pending: list[IAction] = list(turn)
        self.errors: list[IActionError] = []
        self.ended: list[tuple[bool, int]] = []

    def rollDice(self) -> IAction:
        return self.roll

    def selectDice(self) -> IAction:
        return self.assign

    def selectAction(self) -> IAction | None:
        if self.pending:
            return self.pending.pop(0)
        self.pending = list(self.turn)
        return None

    def selectReward(self) -> IAction:
        return Replay()

    def action_error(self, error: IActionError) -> None:
        self.errors.append(error)

    def game_ended(self, win: bool, level: int) -> None:
        self.ended.append((win, level))


def make_manager(mocker: MockerFixture, rows: list[str], gamer: IGamer, monster, player) -> GameManager:
    board = Board(grids=[make_grid(rows, monster)], players=[player])
    return GameManager(
        board=board,
        gamers=[gamer],
        loader_new_game=mocker.Mock(spec=BoardLoader),
        loader_maps=mocker.Mock(spec=GridLoader),
        saver=mocker.Mock(spec=BoardSaver),
        player_manager=PlayerManager(),
        monster_manager=MonsterManager(),
        grid_loader=mocker.Mock(spec=GridLoader),
    )


def test_full_game_the_gamer_rolls_assigns_moves_and_kills_the_monster(mocker: MockerFixture):
    monster = make_monster(attack=1, hp=2, defense=1, range=1)
    player = make_player(hp=10, move=1, attack=1, range=2)
    gamer = ScriptedGamer(
        dice=[(5, 3, 1)],
        assign=AssigneDice(0, 0, 1, 2),  # move 6, attack 4
        turn=[MoveAction(0, 2, 0), AttackAction(0, 0), AttackAction(0, 0)],
    )
    manager = make_manager(mocker, ["P..M"], gamer, monster, player)

    manager.startGame()

    assert gamer.ended == [(True, 0)]
    assert gamer.errors == []
    assert manager.board.current_map.monsters[0].hp == 0  # type: ignore
    assert player.hp == 10


def test_full_game_errors_are_sent_back_to_the_gamer_who_keeps_playing(mocker: MockerFixture):
    # attack die = 1 -> attack_total 2 < 3 (monster defense): the attack fails every turn.
    # The monster kills the player on the first monsters' turn, which ends the game.
    monster = make_monster(attack=100, hp=1, defense=3, range=2)
    player = make_player(hp=1, attack=1, range=2)
    gamer = ScriptedGamer(
        dice=[(1, 1, 1)],
        assign=AssigneDice(0, 0, 1, 2),
        turn=[AttackAction(0, 0)],
    )
    manager = make_manager(mocker, ["PM"], gamer, monster, player)

    manager.startGame()

    assert gamer.ended == [(False, 0)]
    assert len(gamer.errors) == 1
    assert isinstance(gamer.errors[0], NotEnoughAttack)
    assert manager.board.players == []
