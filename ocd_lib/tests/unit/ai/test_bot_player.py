from ocd_lib.actions.DefinedRollDiceAction import DefinedRollDiceAction
from ocd_lib.actions.RollDiceAction import RollDiceAction
from ocd_lib.ai.BotPlayer import BotPlayer
from ocd_lib.ai.Genome import Genome
from utils.ascii_map import make_monster
from utils.game_helpers import map_of, new_game, new_player, roll_and_assign

LEVEL = [
    "P....",
    ".....",
    "....M",
]


def test_the_bot_rolls_the_dice_of_its_player():
    action = BotPlayer(Genome.default(), player=0).roll_dice()

    assert isinstance(action, RollDiceAction) and action.player == 0


def test_the_turn_played_is_the_one_planned_with_the_dice():
    game = new_game([LEVEL], make_monster(), new_player())
    game.execute(DefinedRollDiceAction(0, [(6, 2, 3)]))
    game.next()
    bot = BotPlayer(Genome.default())
    _, planned = bot.planner.choose_dice(game)

    actions = bot.choose_dice(game)
    assert actions
    for action in actions:
        game.execute(action)
    game.next()

    assert [type(a) for a in bot.turn_plan(game)] == [type(a) for a in planned]


def test_without_dice_chosen_by_the_bot_the_turn_is_planned():
    game = new_game([LEVEL], make_monster(), new_player())
    roll_and_assign(game, (5, 2, 2))

    assert isinstance(BotPlayer(Genome.default()).turn_plan(game), list)


def test_there_is_nothing_to_play_in_a_cleared_room():
    game = new_game([LEVEL], make_monster(), new_player())
    roll_and_assign(game, (5, 2, 2))
    map_of(game).monsters[0].hp = 0

    assert BotPlayer(Genome.default()).turn_plan(game) == []
