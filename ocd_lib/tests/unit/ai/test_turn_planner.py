from ocd_lib.actions.AssignDiceAction import AssignDiceAction
from ocd_lib.actions.AttackAction import AttackAction
from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.actions.player_actions.BarbarianAction import BarbarianAction
from ocd_lib.actions.player_actions.RangerAction import RangerAction
from ocd_lib.actions.RewardHpAction import RewardHpAction
from ocd_lib.ai.Genome import Genome
from ocd_lib.ai.TurnPlanner import TurnPlanner
from ocd_lib.factory.PlayerFactory import PlayerFactory
from ocd_lib.managers.GameManager import GameManager
from ocd_lib.models.entities.AbcPlayer import AbcPlayer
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

    actions, plan = TurnPlanner(Genome.default()).choose_dice(game)

    assert len(actions) == 1 and isinstance(actions[0], AssignDiceAction)
    assert isinstance(plan, list)


def test_the_heal_is_a_possible_reward_only_when_the_player_is_hurt():
    game = new_game([LEVEL, LEVEL], make_monster(), new_player(hp=10))
    game.state = StateEndLvl(game.board)
    assert not any(isinstance(a, RewardHpAction) for a in TurnPlanner.possible_actions(game))

    game.board.players[0].hp = 4

    assert any(isinstance(a, RewardHpAction) for a in TurnPlanner.possible_actions(game))
    assert TurnPlanner(Genome.default()).choose_reward(game) is not None


# Le génome du Barbarian est entraîné avec la feature du skill : il utilise le skill de son joueur
SKILL_GENOME = Genome.for_player("Barbarian")
# Un monstre qu'on ne peut ni fuir ni percer, qui tue au premier coup
DEADLY = make_monster(hp=50, defense=50, attack=100, range=20, move=10)


def dice_to_assign(player: AbcPlayer, dice: tuple[int, int, int], monster=None, level=None) -> GameManager:
    game = new_game([level or LEVEL], monster or make_monster(), player)
    game.execute(DefinedRollDiceAction(0, [dice]))
    game.next()
    return game


def character(name: str, hp: int = 6) -> AbcPlayer:
    player = PlayerFactory.create_default(name)
    player.hp = hp
    return player


def test_with_the_skill_the_ranger_can_put_a_die_on_the_range_instead_of_the_move():
    game = dice_to_assign(character("Ranger"), (6, 1, 3))

    options = TurnPlanner(SKILL_GENOME).dice_options(game)

    with_skill = [option for option in options if isinstance(option[0], RangerAction)]
    assert with_skill
    assert all(isinstance(option[1], AssignDiceAction) and option[1].move_dice_index is None for option in with_skill)


def test_a_genome_trained_without_the_skill_does_not_use_it():
    game = dice_to_assign(character("Ranger"), (6, 1, 3))

    assert all(len(option) == 1 for option in TurnPlanner(Genome.default()).dice_options(game))


def test_a_barbarian_at_1_hp_who_would_die_rolls_the_dice_again():
    game = dice_to_assign(character("Barbarian", hp=1), (1, 1, 1), DEADLY)

    actions, plan = TurnPlanner(SKILL_GENOME).choose_dice(game)

    assert len(actions) == 1 and isinstance(actions[0], BarbarianAction)
    assert plan == []


def test_a_barbarian_above_1_hp_can_not_roll_the_dice_again():
    game = dice_to_assign(character("Barbarian", hp=2), (1, 1, 1), DEADLY)

    actions, _ = TurnPlanner(SKILL_GENOME).choose_dice(game)

    assert len(actions) == 1 and isinstance(actions[0], AssignDiceAction)


def test_dice_that_clear_the_room_are_kept():
    game = dice_to_assign(character("Witch"), (1, 2, 1), make_monster(hp=1, defense=1), ["PM..."])

    actions, _ = TurnPlanner(SKILL_GENOME).choose_dice(game)

    assert len(actions) == 1 and isinstance(actions[0], AssignDiceAction)
