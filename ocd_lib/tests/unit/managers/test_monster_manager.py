from ocd_lib.managers.MonsterManager import MonsterManager
from ocd_lib.managers.VerifManager import VerifManager
from utils.ascii_map import ascii_map, make_monster, make_player

# range is counted in cost points: 2 per straight step, 3 per diagonal step
# square maps only: see test_verif_manager_targeting.py for why
OPEN_3 = ["P.M", "...", "..."]
OPEN_5 = ["P...M", ".....", ".....", ".....", "....."]


def test_move_advances_monster_towards_closest_player():
    game_map = ascii_map(OPEN_3, [make_player()])
    MonsterManager().move(game_map)
    assert (game_map.monsters[0].posx, game_map.monsters[0].posy) == (1, 0)


def test_move_does_nothing_when_already_in_range():
    game_map = ascii_map(OPEN_3, [make_player()], make_monster(range=4))
    before = (game_map.monsters[0].posx, game_map.monsters[0].posy)
    MonsterManager().move(game_map)
    assert (game_map.monsters[0].posx, game_map.monsters[0].posy) == before


def test_move_ignores_dead_monster():
    game_map = ascii_map(OPEN_3, [make_player()])
    game_map.monsters[0].hp = 0
    MonsterManager().move(game_map)
    assert (game_map.monsters[0].posx, game_map.monsters[0].posy) == (2, 0)


def test_move_does_nothing_when_all_players_dead():
    game_map = ascii_map(OPEN_3, [make_player()])
    game_map.players[0].hp = 0
    MonsterManager().move(game_map)
    assert (game_map.monsters[0].posx, game_map.monsters[0].posy) == (2, 0)


def test_move_routes_around_wall():
    game_map = ascii_map(["P#M", "...", "..."], [make_player()])
    MonsterManager().move(game_map)
    assert (game_map.monsters[0].posx, game_map.monsters[0].posy) == (2, 1)


def test_move_does_not_step_on_player():
    game_map = ascii_map(["PM.", "...", "..."], [make_player()])
    MonsterManager().move(game_map)
    assert (game_map.monsters[0].posx, game_map.monsters[0].posy) == (1, 0)


def test_move_steps_back_to_its_range_when_the_player_came_close():
    # the player is next to the monster (distance 2): it steps back to hit from its range (4)
    game_map = ascii_map(["..PM.", ".....", ".....", ".....", "....."], [make_player()], make_monster(range=4))
    MonsterManager().move(game_map)
    assert (game_map.monsters[0].posx, game_map.monsters[0].posy) == (4, 0)


def test_move_keeps_the_distance_of_its_range_when_it_can():
    # range 5 (a diagonal step + a straight step): from next to the player, it ends 5 away and still hits
    game_map = ascii_map([".....", ".....", "..PM.", ".....", "....."], [make_player()], make_monster(range=5, move=5))
    monster, player = game_map.monsters[0], game_map.players[0]
    MonsterManager().move(game_map)
    dx, dy = abs(monster.posx - player.posx), abs(monster.posy - player.posy)
    assert min(dx, dy) * 3 + abs(dx - dy) * 2 == 5
    assert VerifManager.is_in_range(monster, player, game_map)


def test_move_does_not_step_back_behind_a_wall_that_hides_the_player():
    # (1, 0) is 4 away from the player, its range, but the wall hides the player: it stays where it hits
    game_map = ascii_map([".....", "M#...", ".P...", ".....", "....."], [make_player()], make_monster(range=4, move=4))
    MonsterManager().move(game_map)
    assert (game_map.monsters[0].posx, game_map.monsters[0].posy) == (0, 1)


def test_move_goes_around_a_monster_that_takes_the_tile_next_to_the_player():
    # M..MP. : the second monster (range 2) can't hit from behind the first one: it goes around it
    rows = ["M..MP.", "......", "......", "......", "......", "......"]
    game_map = ascii_map(rows, [make_player()], make_monster(range=2, move=2))
    for _ in range(5):
        MonsterManager().move(game_map)
    player = game_map.players[0]
    assert all(VerifManager.is_in_range(monster, player, game_map) for monster in game_map.monsters)


def test_move_stays_when_the_player_is_walled_off():
    # the player is walled in a corner: no tile hits it and no path leads to it, the monster waits
    game_map = ascii_map(["P#...", "##...", ".....", ".....", "....M"], [make_player()], make_monster(range=2, move=2))
    MonsterManager().move(game_map)
    monster = game_map.monsters[0]
    assert (monster.posx, monster.posy) == (4, 4)


def test_attack_without_monster_deals_no_damage():
    game_map = ascii_map(["P..", "...", "..."], [make_player()])

    assert MonsterManager().attaque(game_map) == [0]


def test_attack_hits_a_player_in_range_with_attack_divided_by_defense():
    game_map = ascii_map(
        OPEN_3, [make_player(defense=1)], make_monster(attack=4, range=4)
    )

    assert MonsterManager().attaque(game_map) == [4]


def test_attack_returns_the_raw_attack_the_defense_is_applied_later():
    # the defense is applied once on the sum, in StateMonster: attaque() does not reduce it
    game_map = ascii_map(OPEN_3, [make_player(defense=2)], make_monster(attack=5, range=4))

    assert MonsterManager().attaque(game_map) == [5]


def test_attack_does_nothing_when_the_player_is_out_of_range():
    game_map = ascii_map(OPEN_5, [make_player()], make_monster(attack=4, range=4))

    assert MonsterManager().attaque(game_map) == [0]


def test_attack_keeps_an_attack_lower_than_the_defense_so_it_can_be_summed():
    # 2 < 3 defense: alone it does nothing, but it must still count in the sum
    game_map = ascii_map(OPEN_3, [make_player(defense=3)], make_monster(attack=2, range=4))

    assert MonsterManager().attaque(game_map) == [2]


def test_attack_targets_the_closest_player():
    # P1 at x=0, monster at x=3, P2 at x=4: P2 is the closest
    game_map = ascii_map(
        ["P..MP", ".....", ".....", ".....", "....."],
        [make_player(), make_player()],
        make_monster(attack=3, range=2),
    )

    assert MonsterManager().attaque(game_map) == [0, 3]


def test_attack_adds_up_the_damage_of_every_monster_on_the_same_player():
    game_map = ascii_map(
        ["MPM", "...", "..."], [make_player()], make_monster(attack=2, range=2)
    )

    assert MonsterManager().attaque(game_map) == [4]


def test_attack_ignores_a_dead_monster():
    game_map = ascii_map(
        ["MPM", "...", "..."], [make_player()], make_monster(attack=2, range=2)
    )
    game_map.monsters[0].hp = 0

    assert MonsterManager().attaque(game_map) == [2]  # only the living monster hits


def test_attack_ignores_a_monster_with_negative_hp():
    game_map = ascii_map(OPEN_3, [make_player()], make_monster(attack=4, range=4))
    game_map.monsters[0].hp = -3

    assert MonsterManager().attaque(game_map) == [0]


def test_attack_does_not_crash_when_every_player_is_dead():
    game_map = ascii_map(OPEN_3, [make_player()], make_monster(attack=4, range=4))
    game_map.players[0].hp = 0

    assert MonsterManager().attaque(game_map) == [0]


def test_attack_ignores_a_player_walled_off_from_the_monster():
    game_map = ascii_map(
        ["P#M", "##.", "..."], [make_player()], make_monster(attack=4, range=4)
    )

    assert MonsterManager().attaque(game_map) == [0]


def test_attack_hits_the_player_in_range_when_the_closest_one_is_hidden():
    # P1 is the closest by path but behind the wall, P2 is in range and in sight
    game_map = ascii_map(
        ["M#P..", ".....", "...P.", "....."], [make_player(), make_player()], make_monster(attack=2, range=8)
    )

    assert MonsterManager().attaque(game_map) == [0, 2]


def test_attack_adds_up_the_attacks_of_the_monsters_on_the_same_player():
    # alone, 4 // 5 = 0: the attacks must be summed before the defense is applied
    game_map = ascii_map(["MPM"], [make_player(defense=5)], make_monster(attack=4, range=2))

    assert MonsterManager().attaque(game_map) == [8]
