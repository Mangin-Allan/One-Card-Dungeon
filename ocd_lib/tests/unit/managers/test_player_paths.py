"""The player moves along the cheapest path: around the walls, never through a monster."""

import pytest
from ocd_lib.actions.errors.MoveNotValid import MoveNotValid
from ocd_lib.actions.MoveAction import MoveAction
from ocd_lib.managers.VerifManager import VerifManager
from utils.ascii_map import ascii_map, make_monster, make_player

# The player starts at (0, 0), the monster spawns on 'M'.
WALL_IN_THE_WAY = [
    "P#.",
    "...",
    "..M",
]
MONSTER_IN_THE_CORRIDOR = [
    "PM.",
    "###",
    "...",
]


def test_the_cost_goes_around_a_wall() -> None:
    game_map = ascii_map(WALL_IN_THE_WAY, [make_player()])
    player = game_map.players[0]
    player.move_total = 10

    # (2, 0) is 2 orthogonal steps away (4), but the wall forces (0,0) -> (1,1) -> (2,0): 3 + 3.
    assert VerifManager.reachable_tiles(player, game_map)[(2, 0)] == 6


def test_a_move_through_a_wall_is_refused_when_the_detour_is_too_expensive() -> None:
    game_map = ascii_map(WALL_IN_THE_WAY, [make_player()])
    player = game_map.players[0]
    player.move_total = 5

    with pytest.raises(MoveNotValid):
        MoveAction(0, 2, 0).execute(game_map)
    assert (player.posx, player.posy, player.move_total) == (0, 0, 5)


def test_a_move_pays_the_cost_of_the_detour() -> None:
    game_map = ascii_map(WALL_IN_THE_WAY, [make_player()])
    player = game_map.players[0]
    player.move_total = 7

    MoveAction(0, 2, 0).execute(game_map)

    assert (player.posx, player.posy, player.move_total) == (2, 0, 1)


def test_a_monster_blocks_the_way() -> None:
    game_map = ascii_map(MONSTER_IN_THE_CORRIDOR, [make_player()])
    player = game_map.players[0]
    player.move_total = 20

    assert (2, 0) not in VerifManager.reachable_tiles(player, game_map)
    with pytest.raises(MoveNotValid):
        MoveAction(0, 2, 0).execute(game_map)


def test_a_diagonal_step_may_cut_the_corner_of_a_wall() -> None:
    game_map = ascii_map(WALL_IN_THE_WAY, [make_player()])
    player = game_map.players[0]
    player.move_total = 3

    assert VerifManager.reachable_tiles(player, game_map) == {(0, 1): 2, (1, 1): 3}


def test_the_reachable_tiles_are_within_the_move_points_and_free() -> None:
    game_map = ascii_map(WALL_IN_THE_WAY, [make_player()])
    player = game_map.players[0]
    player.move_total = 100

    reachable = VerifManager.reachable_tiles(player, game_map)

    assert (0, 0) not in reachable  # where the player stands
    assert (1, 0) not in reachable  # the wall
    assert (2, 2) not in reachable  # the monster
    assert set(reachable) == {(2, 0), (0, 1), (1, 1), (2, 1), (0, 2), (1, 2)}


def test_a_dead_monster_does_not_block_the_way() -> None:
    game_map = ascii_map(MONSTER_IN_THE_CORRIDOR, [make_player()])
    player = game_map.players[0]
    player.move_total = 20
    game_map.monsters[0].hp = 0  # killed this turn, removed at the end of the turn

    MoveAction(0, 2, 0).execute(game_map)

    assert (player.posx, player.posy, player.move_total) == (2, 0, 16)


def test_the_tile_of_a_dead_monster_can_be_reached() -> None:
    game_map = ascii_map(MONSTER_IN_THE_CORRIDOR, [make_player()])
    player = game_map.players[0]
    player.move_total = 2
    game_map.monsters[0].hp = 0

    assert VerifManager.is_valid_movement(player, 1, 0, game_map)


def test_a_monster_may_step_on_the_tile_of_a_dead_monster() -> None:
    game_map = ascii_map(MONSTER_IN_THE_CORRIDOR, [make_player()])
    dead = game_map.monsters[0]
    dead.hp = 0
    walker = make_monster()
    walker.posx, walker.posy = 2, 0
    game_map.monsters.append(walker)

    assert VerifManager.is_valid_movement(walker, 1, 0, game_map, max_distance=2)
