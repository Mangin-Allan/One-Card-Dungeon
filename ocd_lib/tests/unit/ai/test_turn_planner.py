from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.ai.Genome import Genome
from ocd_lib.ai.TurnPlanner import TurnPlanner
from ocd_lib.state.StateEndLvl import StateEndLvl
from utils.ascii_map import make_monster
from utils.game_helpers import map_of, new_game, new_player, roll_and_assign

LEVEL = [
    "P....",
    ".....",
    "....M",
]


def test_the_same_dice_values_give_one_assignment():
    game = new_game([LEVEL], make_monster(), new_player())
    game.execute(DefinedRollDiceAction(0, [(4, 4, 2)]))
    game.next()

    actions = TurnPlanner.possible_actions(game)

    assert len(actions) == 3
    assert all(isinstance(action, AssignDiceAction) for action in actions)


def test_the_turn_attacks_a_monster_it_can_kill_at_once():
    game = new_game([["PM..."]], make_monster(hp=1, defense=1), new_player())
    roll_and_assign(game, (1, 2, 1))

    plan = TurnPlanner(Genome.default()).plan_turn(game)

    assert len(plan) == 1 and isinstance(plan[0], AttackAction)


def test_planning_a_turn_does_not_change_the_game():
    game = new_game([LEVEL], make_monster(), new_player())
    roll_and_assign(game, (5, 3, 2))
    player = game.board.players[0]
    before = (player.posx, player.posy, player.move_total, [m.hp for m in map_of(game).monsters])

    TurnPlanner(Genome.default()).plan_turn(game)

    assert (player.posx, player.posy, player.move_total, [m.hp for m in map_of(game).monsters]) == before


def test_the_dice_choice_returns_an_assignment_and_the_plan_of_its_turn():
    game = new_game([LEVEL], make_monster(), new_player())
    game.execute(DefinedRollDiceAction(0, [(6, 1, 3)]))
    game.next()

    action, plan = TurnPlanner(Genome.default()).choose_dice(game)

    assert isinstance(action, AssignDiceAction)
    assert isinstance(plan, list)


def test_the_heal_is_a_possible_reward_only_when_the_player_is_hurt():
    game = new_game([LEVEL, LEVEL], make_monster(), new_player(hp=10))
    game.state = StateEndLvl(game.board)
    assert not any(isinstance(a, RewardHpAction) for a in TurnPlanner.possible_actions(game))

    game.board.players[0].hp = 4

    assert any(isinstance(a, RewardHpAction) for a in TurnPlanner.possible_actions(game))
    assert TurnPlanner(Genome.default()).choose_reward(game) is not None
