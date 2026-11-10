from ocd_lib.managers.MonsterManager import MonsterManager
from utils.ascii_map import ascii_map, make_monster, make_player

# range is counted in cost points: 2 per straight step, 3 per diagonal step
# square maps only: see test_verif_manager_targeting.py for why
OPEN_3 = ["P.M", "...", "..."]
OPEN_5 = ["P...M", ".....", ".....", ".....", "....."]


def test_move_does_nothing_for_now():
    game_map = ascii_map(OPEN_3, [make_player()])
    before = [(m.posx, m.posy) for m in game_map.monsters]

    assert MonsterManager().move(game_map) is None
    assert [(m.posx, m.posy) for m in game_map.monsters] == before


def test_attack_without_monster_deals_no_damage():
    game_map = ascii_map(["P..", "...", "..."], [make_player()])

    assert MonsterManager().attaque(game_map) == [0]


def test_attack_hits_a_player_in_range_with_attack_divided_by_defense():
    game_map = ascii_map(OPEN_3, [make_player(defense=1)], make_monster(attack=4, range=4))

    assert MonsterManager().attaque(game_map) == [4]


def test_attack_is_reduced_by_the_defense_of_the_player():
    game_map = ascii_map(OPEN_3, [make_player(defense=2)], make_monster(attack=5, range=4))

    assert MonsterManager().attaque(game_map) == [2]


def test_attack_does_nothing_when_the_player_is_out_of_range():
    game_map = ascii_map(OPEN_5, [make_player()], make_monster(attack=4, range=4))

    assert MonsterManager().attaque(game_map) == [0]


def test_attack_does_nothing_when_defense_absorbs_the_whole_attack():
    game_map = ascii_map(OPEN_3, [make_player(defense=3)], make_monster(attack=2, range=4))

    assert MonsterManager().attaque(game_map) == [0]


def test_attack_targets_the_closest_player():
    # P1 at x=0, monster at x=3, P2 at x=4: P2 is the closest
    game_map = ascii_map(["P..MP", ".....", ".....", ".....", "....."], [make_player(), make_player()], make_monster(attack=3, range=2))

    assert MonsterManager().attaque(game_map) == [0, 3]


def test_attack_adds_up_the_damage_of_every_monster_on_the_same_player():
    game_map = ascii_map(["MPM", "...", "..."], [make_player()], make_monster(attack=2, range=2))

    assert MonsterManager().attaque(game_map) == [4]


def test_attack_ignores_a_dead_monster():
    game_map = ascii_map(["MPM", "...", "..."], [make_player()], make_monster(attack=2, range=2))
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
    game_map = ascii_map(["P#M", "##.", "..."], [make_player()], make_monster(attack=4, range=4))

    assert MonsterManager().attaque(game_map) == [0]
