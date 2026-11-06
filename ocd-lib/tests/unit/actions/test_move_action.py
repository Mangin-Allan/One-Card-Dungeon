from actions.MoveAction import MoveAction
from utils.ascii_map import ascii_map, make_player


def make_map():
    player = make_player()
    player.move_total = 10  # type: ignore
    return ascii_map(["P......", "......."], [player])


def test_move_action_moves_the_player_to_the_given_column_and_row():
    game_map = make_map()

    MoveAction(0, 3, 1).execute(game_map)

    player = game_map.players[0]
    assert (player.posx, player.posy) == (3, 1)


def test_move_action_checks_the_row_too():
    game_map = make_map()

    MoveAction(0, 3, 5).execute(game_map)  # row 5 does not exist

    player = game_map.players[0]
    assert (player.posx, player.posy) == (0, 0)


def test_move_action_ignores_an_invalid_move():
    game_map = make_map()

    MoveAction(0, 9, 0).execute(game_map)  # past the last column

    player = game_map.players[0]
    assert (player.posx, player.posy) == (0, 0)
