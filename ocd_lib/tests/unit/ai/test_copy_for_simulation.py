import pickle

from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.state.StateEndLvl import StateEndLvl
from ocd_lib.state.StateRollDice import StateRollDice
from utils.ascii_map import make_monster
from utils.game_helpers import map_of, new_game, new_player, roll_and_assign

LEVEL = [
    "P....",
    ".....",
    "....M",
]


def test_a_move_on_the_copy_leaves_the_game_unchanged():
    game = new_game([LEVEL], make_monster(), new_player())
    roll_and_assign(game, (3, 1, 1))

    copy = game.copy_for_simulation()
    copy.execute(MoveAction(0, 1, 0))

    assert (copy.board.players[0].posx, game.board.players[0].posx) == (1, 0)
    assert map_of(copy).players[0] is copy.board.players[0]


def test_the_copy_keeps_the_dead_monsters_so_their_indexes_stay_the_same():
    game = new_game([["P..MM"]], make_monster(), new_player())
    map_of(game).monsters[0].hp = 0

    copy = game.copy_for_simulation()

    assert [m.hp for m in map_of(copy).monsters] == [0, 5]
    assert map_of(copy).monsters[1] is not map_of(game).monsters[1]


def test_the_copy_does_not_call_the_listeners_of_the_screen():
    player = new_player()
    game = new_game([LEVEL], make_monster(), player)
    calls: list[int] = []
    player.add_change_listener(lambda: calls.append(1))

    game.copy_for_simulation().board.players[0].posx = 2

    assert calls == []


def test_the_copied_state_has_its_own_list_of_rolled_players():
    game = new_game([LEVEL], make_monster(), new_player())
    assert isinstance(game.state, StateRollDice)

    copy = game.copy_for_simulation()
    assert isinstance(copy.state, StateRollDice)
    copy.state.players_rolled_dice.append(0)

    assert game.state.players_rolled_dice == []


def test_the_copied_end_of_level_state_has_its_own_list_of_rewarded_players():
    game = new_game([LEVEL, LEVEL], make_monster(), new_player())
    game.state = StateEndLvl(game.board)

    copy = game.copy_for_simulation()
    assert isinstance(copy.state, StateEndLvl)
    copy.state.rewarded_player.append(0)

    assert game.state.rewarded_player == []


def test_the_monsters_of_a_map_do_not_share_the_listeners_of_the_screen():
    game = new_game([["P..MM"]], make_monster(), new_player())
    first, second = map_of(game).monsters
    calls: list[int] = []
    first.add_change_listener(lambda: calls.append(1))

    second.hp -= 1

    assert calls == []
    assert map_of(game).grid.monster._change_listeners == []


def test_the_copy_can_be_sent_to_a_process_while_the_screen_listens_to_the_game():
    game = new_game([LEVEL], make_monster(), new_player())
    for entity in [*game.board.players, *map_of(game).monsters]:
        entity.add_change_listener(lambda: None)  # a lambda cannot be pickled, like a surface

    pickle.dumps(game.copy_for_simulation())
