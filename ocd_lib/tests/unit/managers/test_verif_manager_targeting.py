from utils.ascii_map import ascii_map, make_monster, make_player

from ocd_lib.managers.VerifManager import VerifManager

OPEN_5 = [".....", ".....", ".....", ".....", "....."]


def draw(rows: list[str], players: int = 1):
    return ascii_map(rows, [make_player() for _ in range(players)], make_monster(range=6))


### _get_shortest_paths ###

def test_shortest_paths_costs_2_orthogonally_and_3_diagonally():
    game_map = draw(["M....", *OPEN_5[1:4], "....P"])

    costs = VerifManager._get_shortest_paths(0, 0, game_map)  # type: ignore

    assert costs[(0, 0)] == 0
    assert costs[(1, 0)] == 2
    assert costs[(0, 1)] == 2
    assert costs[(1, 1)] == 3
    assert costs[(2, 1)] == 5  # one diagonal then one straight
    assert costs[(4, 4)] == 12  # four diagonals


def test_shortest_paths_go_around_a_wall():
    game_map = draw(["M#...", "##...", "....P", ".....", "....."])

    costs = VerifManager._get_shortest_paths(0, 0, game_map)  # type: ignore

    # the corner is walled in: nothing is reachable
    assert costs == {(0, 0): 0}


def test_shortest_paths_ignore_walls_in_the_way():
    straight = draw(["M....", *OPEN_5[1:4], "....P"])
    walled = draw(["M....", ".##..", ".....", ".....", "....P"])

    costs_open = VerifManager._get_shortest_paths(0, 0, straight)  # type: ignore
    costs_walled = VerifManager._get_shortest_paths(0, 0, walled)  # type: ignore

    assert (1, 1) not in costs_walled
    assert costs_walled[(4, 4)] >= costs_open[(4, 4)]


### more_close_player ###

def test_more_close_player_picks_the_cheapest_path():
    game_map = draw(["P....", ".....", "..M..", ".....", "....P"], players=2)
    monster = game_map.monsters[0]
    monster.posx, monster.posy = 3, 3  # next to the second player

    assert VerifManager.more_close_player(monster, game_map) == 1


def test_more_close_player_skips_dead_players():
    game_map = draw(["P....", ".....", ".....", ".....", "M...P"], players=2)
    game_map.players[0].hp = 0

    assert VerifManager.more_close_player(game_map.monsters[0], game_map) == 1


def test_more_close_player_returns_minus_one_when_everybody_is_dead():
    game_map = draw(["P....", ".....", ".....", ".....", "M...."])
    game_map.players[0].hp = 0

    assert VerifManager.more_close_player(game_map.monsters[0], game_map) == -1


def test_more_close_player_breaks_a_tie_with_the_line_of_sight():
    # both players cost the same: the one the monster can see wins
    game_map = draw(["P....", ".....", "..M..", ".....", "....P"], players=2)
    monster = game_map.monsters[0]
    monster.posx, monster.posy = 2, 2
    game_map.grid.tiles[1][1] = type(game_map.grid.tiles[1][1])(
        walkable=False, spawn_monster=False, spawn_player=False
    )  # wall between the monster and P1, on the diagonal

    assert VerifManager.more_close_player(monster, game_map) == 1


### the matrix is tiles[row][col] and posx is the column, posy the row (like Map) ###

def test_line_of_sight_is_blocked_by_a_wall_drawn_on_the_row():
    # wall at row 0, column 2: between the monster (column 4) and the player (column 0)
    game_map = draw(["P.#.M", *OPEN_5[1:]])
    monster, player = game_map.monsters[0], game_map.players[0]

    assert VerifManager.has_line_of_sight(monster, player, game_map) is False


def test_line_of_sight_is_clear_when_the_wall_is_on_another_row():
    game_map = draw(["P...M", ".#...", *OPEN_5[2:]])
    monster, player = game_map.monsters[0], game_map.players[0]

    assert VerifManager.has_line_of_sight(monster, player, game_map) is True


def test_shortest_paths_work_on_a_map_wider_than_it_is_high():
    game_map = draw(["P.M....", "......."])

    costs = VerifManager._get_shortest_paths(0, 0, game_map)  # type: ignore

    assert costs[(6, 1)] == 13  # 6 columns, 1 row: one diagonal + five straight
    assert (7, 0) not in costs
    assert (0, 2) not in costs


def test_shortest_paths_follow_a_wall_on_the_row():
    game_map = draw(["P#...", ".#...", ".#...", ".#...", "....."])

    costs = VerifManager._get_shortest_paths(0, 0, game_map)  # type: ignore

    assert (1, 0) not in costs and (1, 3) not in costs  # the wall column
    assert costs[(2, 4)] > costs[(0, 4)]  # the way goes round the bottom


def test_more_close_player_works_on_a_wide_map():
    game_map = draw(["P....M.", ".......", "......P"], players=2)

    assert VerifManager.more_close_player(game_map.monsters[0], game_map) == 1


def test_valid_movement_uses_columns_for_x_and_rows_for_y():
    game_map = draw(["P.....M", "......."])
    player = game_map.players[0]
    player.move_total = 20  # type: ignore

    assert VerifManager.is_valid_movement(player, 6, 1, game_map) is True   # last column, last row
    assert VerifManager.is_valid_movement(player, 7, 0, game_map) is False  # past the last column
    assert VerifManager.is_valid_movement(player, 0, 2, game_map) is False  # past the last row


def test_more_close_player_skips_a_player_the_monster_cannot_reach():
    game_map = draw(["P#M..", "##...", ".....", ".....", "....P"], players=2)

    assert VerifManager.more_close_player(game_map.monsters[0], game_map) == 1


### line of sight through a corner (the line passes exactly between two tiles) ###

def test_line_of_sight_passes_a_corner_when_one_side_is_free():
    # from (0,0) to (2,1) the line passes between (1,0) and (1,1): (1,0) is free
    game_map = draw(["M....", ".#P..", *OPEN_5[2:]])
    monster, player = game_map.monsters[0], game_map.players[0]

    assert VerifManager.has_line_of_sight(monster, player, game_map) is True
    assert VerifManager.has_line_of_sight(player, monster, game_map) is True


def test_line_of_sight_is_blocked_by_a_corner_walled_on_both_sides():
    game_map = draw(["M#...", ".#P..", *OPEN_5[2:]])
    monster, player = game_map.monsters[0], game_map.players[0]

    assert VerifManager.has_line_of_sight(monster, player, game_map) is False
    assert VerifManager.has_line_of_sight(player, monster, game_map) is False


def test_line_of_sight_is_symmetric_everywhere():
    rows = ["M.#.....", "..#..#..", "....#...", ".#......", "...##..#", "#.......", "..#..#..", ".......P"]
    game_map = draw(rows)
    a, b = game_map.monsters[0], game_map.players[0]
    cells = [(x, y) for y, row in enumerate(rows) for x, char in enumerate(row) if char != "#"]

    for ax, ay in cells:
        for bx, by in cells:
            a.posx, a.posy, b.posx, b.posy = ax, ay, bx, by
            assert VerifManager.has_line_of_sight(a, b, game_map) == VerifManager.has_line_of_sight(b, a, game_map), (
                (ax, ay), (bx, by)
            )


def test_more_close_attackable_player_skips_a_closer_player_it_cannot_hit():
    # P1 (2,0) is the cheapest by path but hidden by the wall; P2 (3,2) can be hit
    game_map = ascii_map(["M#P..", ".....", "...P.", "....."], [make_player(), make_player()], make_monster(range=8))

    assert VerifManager.more_close_player(game_map.monsters[0], game_map) == 0
    assert VerifManager.more_close_attackable_player(game_map.monsters[0], game_map) == 1


def test_more_close_attackable_player_returns_minus_one_when_nobody_can_be_hit():
    game_map = ascii_map(["M#P..", ".....", ".....", "....."], [make_player()], make_monster(range=8))

    assert VerifManager.more_close_attackable_player(game_map.monsters[0], game_map) == -1


def test_line_of_sight_goes_between_two_walls_touching_by_the_corner():
    # game rule: an exact diagonal passes between two walls that only touch by the corner
    # (consistent with the moves, Dijkstra also walks through it)
    game_map = draw(["M#...", "#P...", *OPEN_5[2:]])
    monster, player = game_map.monsters[0], game_map.players[0]

    assert VerifManager.has_line_of_sight(monster, player, game_map) is True
    assert VerifManager.has_line_of_sight(player, monster, game_map) is True
